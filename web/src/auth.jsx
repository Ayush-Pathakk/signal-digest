import React,{useEffect,useState,useCallback} from 'react';
import {
  authConfigured,cloudSyncEnabled,observeReaderAuth,signInReaderWithGoogle,
  signOutReader,authErrorMessage,
} from './auth.js';
import './auth.css';

export function useReaderAuth() {
  const [user,setUser] = useState(null);
  const [loading,setLoading] = useState(authConfigured);
  const [error,setError] = useState('');
  const [attempt,setAttempt] = useState(0);
  useEffect(() => observeReaderAuth(
    identity => {setUser(identity);setLoading(false);setError('');},
    failure => {setUser(null);setLoading(false);setError(authErrorMessage(failure));}
  ),[attempt]);
  const retry = useCallback(()=>{setLoading(authConfigured);setError('');setAttempt(n=>n+1);},[]);
  const signOut = useCallback(async () => {
    await signOutReader();
    setUser(null);
  },[]);
  return {
    configured:authConfigured,googleEnabled:authConfigured,
    syncEnabled:cloudSyncEnabled,user,loading,error,recovering:false,signOut,retry,
  };
}

function GoogleMark() {
  return <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true">
    <path fill="#4285F4" d="M43.61 24.46a22.1 22.1 0 0 0-.38-4H24v7.58h11.02a9.42 9.42 0 0 1-4.09 6.19v5.15h6.63c3.88-3.57 6.05-8.84 6.05-14.92Z"/>
    <path fill="#34A853" d="M24 44c5.5 0 10.12-1.82 13.5-4.62l-6.62-5.15c-1.84 1.23-4.19 1.96-6.88 1.96-5.32 0-9.82-3.59-11.43-8.41H5.72v5.31A20 20 0 0 0 24 44Z"/>
    <path fill="#FBBC05" d="M12.57 27.78A12.03 12.03 0 0 1 11.95 24c0-1.31.23-2.58.62-3.78v-5.31H5.72A19.99 19.99 0 0 0 4 24c0 3.23.77 6.28 1.72 9.09l6.85-5.31Z"/>
    <path fill="#EA4335" d="M24 11.81c3 0 5.68 1.03 7.79 3.04l5.85-5.85C34.1 5.7 29.5 4 24 4A20 20 0 0 0 5.72 14.91l6.85 5.31C14.18 15.4 18.68 11.81 24 11.81Z"/>
  </svg>;
}

export function AccountPage({mode='login',account,onContinue,onGuest}) {
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState('');
  useEffect(()=>{setMessage('');},[mode]);
  const signup = mode === 'signup';
  const continueAsGuest = onGuest || (()=>{window.location.hash='#home';});
  const continueReading = onContinue || (()=>{window.location.hash='#interests';});
  const enter = async () => {
    if (busy || !account.configured || account.loading || account.error) return;
    setMessage('');
    setBusy(true);
    try {
      await signInReaderWithGoogle();
      continueReading();
    } catch(error) {setMessage(authErrorMessage(error));}
    finally {setBusy(false);}
  };
  const leave = async () => {
    setMessage('');
    setBusy(true);
    try {
      await account.signOut();
      continueAsGuest();
    } catch(error) {setMessage(authErrorMessage(error));}
    finally {setBusy(false);}
  };
  return <section className="reader-auth" aria-labelledby="reader-auth-title">
    <aside className="reader-auth-aside">
      <p className="reader-auth-kicker">THE READER EDITION / SIGNAL DIGEST</p>
      <h2>News that fits your day.</h2>
      <p>Follow AI, technology and business from an India-first perspective. Keep your reading focused; stay curious without the noise.</p>
      <div className="reader-auth-aside-rule"/>
      <p className="reader-auth-note">All stories remain available without an account.</p>
    </aside>
    <div className="reader-auth-panel">
      <p className="reader-auth-kicker">{signup?'JOIN SIGNAL DIGEST':'WELCOME BACK'}</p>
      <h1 id="reader-auth-title">{account.user?'Your reader account':signup?'Create an account':'Log in'}</h1>
      {account.user?<div className="reader-auth-content">
        <p>Signed in with Google{account.user.email?' as '+account.user.email:''}.</p>
        <button className="reader-auth-primary" type="button" disabled={busy} onClick={continueReading}>Continue reading <span aria-hidden="true">→</span></button>
        <button className="reader-auth-secondary" type="button" disabled={busy} onClick={leave}>Sign out</button>
      </div>:!account.configured?<div className="reader-auth-content">
        <p role="status" className="reader-auth-unavailable"><strong>Accounts are not configured yet.</strong> You can still read the full edition and personalize your experience on this device.</p>
        <button className="reader-auth-primary" type="button" onClick={continueAsGuest}>Continue as guest <span aria-hidden="true">→</span></button>
      </div>:<div className="reader-auth-content">
        <p>{signup?'Use your Google account to join. Returning users can use the same button.':'Continue securely using your Google account.'} No password is collected by Signal Digest.</p>
        <button className="reader-auth-google" type="button" disabled={account.loading||busy||Boolean(account.error)} onClick={enter}>
          <GoogleMark/>
          <span>{account.loading?'Checking account…':busy?'Opening Google…':'Continue with Google'}</span>
        </button>
        {(message||account.error)&&<p className="reader-auth-error" role="alert">{message||account.error}</p>}
        {account.error&&<button className="reader-auth-secondary" type="button" onClick={account.retry}>Retry account connection</button>}
        <button className="reader-auth-secondary" type="button" onClick={continueAsGuest}>Continue as guest</button>
        <p className="reader-auth-note">Google handles sign-in. Your reading preferences {account.syncEnabled?'can be synced if you choose to enable it.':'stay on this device.'}</p>
      </div>}
      {account.user&&message&&<p className="reader-auth-error" role="alert">{message}</p>}
      {!account.user&&account.configured&&<p className="reader-auth-switch">{signup?'Already have an account?':'New here?'} <a href={signup?'#login':'#signup'}>{signup?'Log in':'Sign up'}</a></p>}
    </div>
  </section>;
}
