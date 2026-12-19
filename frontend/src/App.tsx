import React, { useEffect, useState } from 'react';
import { Login } from './pages/Login';
import { IntakeWizard } from './pages/IntakeWizard';
import { Dashboard } from './pages/Dashboard';
import { Chat } from './pages/Chat';
import { profileAPI, authAPI, AUTH_UNAUTHORIZED_EVENT } from './services/api';
import { NavBar } from './components/NavBar';
import { isNotFound, isUnauthorized } from './utils/apiError';

type PageView = 'DASHBOARD' | 'CHAT' | 'WIZARD';

export const App: React.FC = () => {
  const [authenticated, setAuthenticated] = useState(authAPI.isAuthenticated());
  const [profileComplete, setProfileComplete] = useState<boolean | null>(null);
  const [currentView, setCurrentView] = useState<PageView>('DASHBOARD');
  const [checking, setChecking] = useState(true);
  const [profileCheckError, setProfileCheckError] = useState('');

  const checkProfileState = async () => {
    if (!authenticated) {
      setChecking(false);
      return;
    }

    setChecking(true);
    setProfileCheckError('');
    
    try {
      await profileAPI.getProfile();
      setProfileComplete(true);
      setCurrentView('DASHBOARD');
    } catch (err: any) {
      if (isNotFound(err)) {
        setProfileComplete(false);
        setCurrentView('WIZARD');
      } else if (isUnauthorized(err)) {
        authAPI.logout();
        setAuthenticated(false);
        setProfileComplete(null);
      } else {
        setProfileCheckError('Unable to load your health profile. Please check your connection and try again.');
      }
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    checkProfileState();
  }, [authenticated]);

  useEffect(() => {
    const handleUnauthorized = () => {
      authAPI.logout();
      setAuthenticated(false);
      setProfileComplete(null);
      setCurrentView('DASHBOARD');
      setProfileCheckError('');
    };
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
    return () => window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, handleUnauthorized);
  }, []);

  const handleLoginSuccess = () => {
    setAuthenticated(true);
    setChecking(true);
  };

  const handleLogout = () => {
    authAPI.logout();
    setAuthenticated(false);
    setProfileComplete(null);
    setCurrentView('DASHBOARD');
    setProfileCheckError('');
  };

  if (checking) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-100">
        <div className="w-12 h-12 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-elderly-base font-semibold">Synchronizing healthcare profile...</p>
      </div>
    );
  }

  if (!authenticated) {
    return <Login onLoginSuccess={handleLoginSuccess} />;
  }

  if (profileCheckError) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-100 px-4">
        <div className="w-full max-w-lg glass-panel rounded-3xl p-8 text-center space-y-5">
          <p className="text-elderly-lg font-semibold text-rose-200">{profileCheckError}</p>
          <button
            type="button"
            onClick={() => {
              setChecking(true);
              checkProfileState();
            }}
            className="py-3 px-8 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 font-bold text-elderly-base"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (profileComplete === false) {
    return (
      <IntakeWizard 
        onComplete={() => {
          setProfileComplete(true);
          setCurrentView('DASHBOARD');
        }} 
      />
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <NavBar 
        currentView={currentView}
        onNavigate={setCurrentView}
        onLogout={handleLogout}
      />
      <div className="flex-1">
        {currentView === 'DASHBOARD' && (
          <Dashboard />
        )}
        {currentView === 'CHAT' && (
          <Chat />
        )}
        {currentView === 'WIZARD' && (
          <IntakeWizard 
            standalone={false}
            onComplete={() => {
              setProfileComplete(true);
              setCurrentView('DASHBOARD');
            }} 
          />
        )}
      </div>
    </div>
  );
};

export default App;
