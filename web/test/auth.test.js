import test from 'node:test';
import assert from 'node:assert/strict';
import {
  readFirebaseConfig,readerIdentity,authErrorMessage,authConfigured,cloudSyncEnabled,createReaderAuthAdapter,
  initializeReaderAuth,observeReaderAuth,signInReaderWithGoogle,loadReaderPreferences,saveReaderPreferences,
} from '../src/auth.js';

test('valid public Firebase config accepted, incomplete and malformed config rejected',()=>{
  const values = {
    VITE_FIREBASE_API_KEY:'AIzaEXAMPLE_NOT_A_REAL_KEY_12345678901234',
    VITE_FIREBASE_AUTH_DOMAIN:'example-project.firebaseapp.com',
    VITE_FIREBASE_PROJECT_ID:'example-project',
    VITE_FIREBASE_APP_ID:'1:100000000:web:abcdef0123456789',
  };
  assert.equal(readFirebaseConfig(values)?.projectId,'example-project');
  assert.equal(readFirebaseConfig({}),null);
  assert.equal(readFirebaseConfig({...values,VITE_FIREBASE_API_KEY:'secret'}),null);
  assert.equal(readFirebaseConfig({...values,VITE_FIREBASE_AUTH_DOMAIN:'untrusted.example.com'}),null);
  assert.equal(readFirebaseConfig({...values,VITE_FIREBASE_AUTH_DOMAIN:'other-project.firebaseapp.com'}),null);
  assert.equal(readFirebaseConfig({...values,VITE_FIREBASE_APP_ID:''}),null);
});

test('only identity fields are exposed, never session tokens',()=>{
  assert.deepEqual(readerIdentity({uid:'abc',email:'reader@example.test',displayName:'Reader',refreshToken:'private'}),{
    id:'abc',uid:'abc',email:'reader@example.test',displayName:'Reader',
  });
  assert.equal(readerIdentity(null),null);
});

test('unconfigured deployment is guest only and cannot collect, sync or submit credentials',async()=>{
  assert.equal(authConfigured,false);
  assert.equal(cloudSyncEnabled,false);
  assert.equal(await initializeReaderAuth(),null);
  let observed;
  const stop = observeReaderAuth(value=>{observed=value;},()=>assert.fail('Unexpected provider error'));
  assert.equal(observed,null); stop();
  await assert.rejects(signInReaderWithGoogle(),/not-ready/);
  assert.equal(await loadReaderPreferences('abc'),null);
  assert.equal(await saveReaderPreferences('abc',{interests:['ai']}),false);
});

test('provider errors are actionable and do not disclose raw sensitive details',()=>{
  assert.match(authErrorMessage({code:'auth/popup-blocked'}),/blocked/);
  assert.match(authErrorMessage({code:'auth/unauthorized-domain'}),/not authorized/);
  assert.ok(!authErrorMessage(new Error('SECRET raw provider detail')).includes('SECRET'));
});

test('mocked configured lifecycle uses Google popup, listens for session changes and signs out',async()=>{
  const auth={currentUser:null};
  const observers=new Set();
  const emit=()=>observers.forEach(fn=>fn(auth.currentUser));
  let configuredProvider,initialized=0,signIns=0;
  class GoogleAuthProvider {
    setCustomParameters(params){configuredProvider=params;}
  }
  const appSdk={getApps:()=>[],initializeApp:(config,name)=>{initialized++;return {config,name};}};
  const authSdk={
    getAuth:()=>auth,GoogleAuthProvider,
    onAuthStateChanged:(_,callback)=>{observers.add(callback);callback(auth.currentUser);return ()=>observers.delete(callback);},
    async signInWithPopup(){
      signIns++;
      auth.currentUser={uid:'reader-1',displayName:'Reader',email:'reader@example.test',refreshToken:'never expose'};
      emit();return {user:auth.currentUser};
    },
    async signOut(){auth.currentUser=null;emit();},
  };
  const service=createReaderAuthAdapter({projectId:'example-project'},async()=>[appSdk,authSdk]);
  await service.initialize();
  await service.initialize();
  const states=[];
  const dispose=service.observe(user=>states.push(user),()=>assert.fail('Unexpected auth error'));
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(initialized,1);
  assert.equal(states[0],null);
  const user=await service.signIn();
  assert.equal(signIns,1);
  assert.deepEqual(configuredProvider,{prompt:'select_account'});
  assert.equal(user.id,'reader-1');
  assert.equal(user.refreshToken,undefined);
  assert.deepEqual(states[1],user);
  await service.signOut();
  assert.equal(states[2],null);
  dispose();
  assert.equal(observers.size,0);
});
