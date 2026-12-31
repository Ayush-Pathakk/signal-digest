/**
 * Reader accounts use Firebase Auth.  Credentials are handled only by Google.
 * No project configuration means guest-only mode (including zero provider calls).
 */
const env = import.meta.env || {};
const trim = value => typeof value === 'string' ? value.trim() : '';

export function readFirebaseConfig(values = {}) {
  const apiKey = trim(values.VITE_FIREBASE_API_KEY);
  const authDomain = trim(values.VITE_FIREBASE_AUTH_DOMAIN);
  const projectId = trim(values.VITE_FIREBASE_PROJECT_ID);
  const appId = trim(values.VITE_FIREBASE_APP_ID);
  if (!/^AIza[A-Za-z0-9_-]{20,}$/.test(apiKey) ||
      !/^[a-z0-9][a-z0-9-]{4,62}$/.test(projectId) ||
      authDomain !== projectId + '.firebaseapp.com' ||
      !/^1:\d+:web:[a-f0-9]{6,}$/i.test(appId)) return null;
  return {apiKey,authDomain,projectId,appId};
}

export const firebaseConfig = readFirebaseConfig(env);
export const authConfigured = Boolean(firebaseConfig);
export const cloudSyncEnabled = authConfigured && env.VITE_FIREBASE_ENABLE_SYNC === 'true';

const APP_NAME = 'signal-digest-reader';
const loadFirebaseAuth = () => Promise.all([import('firebase/app'), import('firebase/auth')]);

// The SDK loader is injectable so the session lifecycle is tested without
// contacting Google or Firebase.
export function createReaderAuthAdapter(config,loadSdk=loadFirebaseAuth) {
  let appInstance=null,authInstance=null,authSdk=null,initialization=null;
  function initialize() {
    if (!config) return Promise.resolve(null);
    if (!initialization) {
      initialization=loadSdk().then(([appModule,sdk])=>{
        const existing=appModule.getApps().find(app=>app.name===APP_NAME);
        appInstance=existing||appModule.initializeApp(config,APP_NAME);
        authSdk=sdk;
        authInstance=sdk.getAuth(appInstance);
        return authInstance;
      }).catch(error=>{initialization=null;throw error;});
    }
    return initialization;
  }
  function observe(onUpdate,onError) {
    let disposed=false,unsubscribe=null;
    if (!config) {onUpdate(null);return ()=>{};}
    initialize().then(auth=>{
      if (disposed) return;
      unsubscribe=authSdk.onAuthStateChanged(auth,
        user=>{if(!disposed)onUpdate(readerIdentity(user));},
        error=>{if(!disposed)onError(error);});
    }).catch(error=>{if(!disposed)onError(error);});
    return ()=>{disposed=true;unsubscribe?.();};
  }
  function signIn() {
    if(!authInstance||!authSdk)return Promise.reject(new Error('auth/not-ready'));
    // Start directly from a user click so browsers permit the popup.
    const provider=new authSdk.GoogleAuthProvider();
    provider.setCustomParameters({prompt:'select_account'});
    return authSdk.signInWithPopup(authInstance,provider).then(result=>readerIdentity(result.user));
  }
  async function signOut() {
    if(authInstance&&authSdk)await authSdk.signOut(authInstance);
  }
  return {initialize,observe,signIn,signOut,
    getApp:()=>appInstance,getCurrentUser:()=>readerIdentity(authInstance?.currentUser)};
}

// Only the identity fields needed to render the signed-in reader are exposed.
export function readerIdentity(user) {
  if(!user||typeof user.uid!=='string'||!user.uid)return null;
  return {
    id:user.uid,uid:user.uid,
    email:typeof user.email==='string'?user.email:'',
    displayName:typeof user.displayName==='string'?user.displayName:'',
  };
}
const adapter=createReaderAuthAdapter(firebaseConfig);
export const initializeReaderAuth=adapter.initialize;
export const observeReaderAuth=adapter.observe;
export const signInReaderWithGoogle=adapter.signIn;
export const signOutReader=adapter.signOut;

export function authErrorMessage(error) {
  switch (error?.code || error?.message) {
    case 'auth/popup-closed-by-user': return 'Google sign-in was cancelled. You can try again.';
    case 'auth/cancelled-popup-request': return 'Another sign-in attempt was cancelled. Please try once more.';
    case 'auth/popup-blocked': return 'Your browser blocked the Google popup. Allow popups for this site and try again.';
    case 'auth/unauthorized-domain': return 'This website is not authorized for Google sign-in yet. You can continue reading as a guest.';
    case 'auth/operation-not-allowed': return 'Google sign-in is not enabled for this project yet. You can continue reading as a guest.';
    case 'auth/network-request-failed': return 'Cannot reach the sign-in service. Check your connection and try again, or continue as a guest.';
    case 'auth/account-exists-with-different-credential': return 'This Google address already uses another sign-in method. Please contact support.';
    case 'auth/too-many-requests': return 'Too many attempts. Wait before trying again.';
    case 'auth/not-ready': return 'Reader sign-in is still loading. Please try again in a moment.';
    default: return 'Account access is temporarily unavailable. You can continue reading as a guest.';
  }
}

// Optional cloud storage is OFF unless the owner's own project and private
// Firestore rules are set up. Never migrate guest data automatically.
async function preferencesDocument(userId) {
  if (!cloudSyncEnabled) return null;
  await initializeReaderAuth();
  if (adapter.getCurrentUser()?.uid !== userId)
    throw new Error('Reader preferences are available only to their signed-in owner.');
  const sdk = await import('firebase/firestore');
  const ref = sdk.doc(sdk.getFirestore(adapter.getApp()),'readerPreferences',userId);
  return {sdk,ref};
}

export async function loadReaderPreferences(userId) {
  const ctx = await preferencesDocument(userId);
  if (!ctx) return null;
  const snapshot = await ctx.sdk.getDoc(ctx.ref);
  if (!snapshot.exists()) return null;
  try {
    const stored = snapshot.data()?.preferencesJson;
    if (typeof stored !== 'string' || stored.length > 32768) return null;
    const preferences = JSON.parse(stored);
    return preferences && typeof preferences === 'object' && !Array.isArray(preferences) ? preferences : null;
  } catch {return null;}
}

export async function saveReaderPreferences(userId,preferences) {
  if (!cloudSyncEnabled) return false;
  if (!preferences || typeof preferences !== 'object' || Array.isArray(preferences))
    throw new Error('Preferences must be an object.');
  const preferencesJson = JSON.stringify(preferences);
  if (!preferencesJson || preferencesJson.length > 32768)
    throw new Error('Reader preferences are too large to sync.');
  const {sdk,ref} = await preferencesDocument(userId);
  await sdk.setDoc(ref,{preferencesJson,updatedAt:sdk.serverTimestamp()});
  return true;
}
