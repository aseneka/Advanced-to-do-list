import React, { useState } from 'react';
import Auth from './components/Auth';
import Dashboard from './components/Dashboard';
import UserProfile from './components/UserProfiles';
import './App.css';

function App() {
  const [token, setToken] = useState(localStorage.getItem('token') || null);
  const [view, setView] = useState('dashboard'); //new state to manage the current view

  const handleLogout = () => {
    setToken(null);
    localStorage.removeItem('token');
    setView('dashboard'); //reset the view to the auth component when logging out
  };

  return (
    <div className="App">
      <h1>Flicks To-Do List</h1>
      <main>
        {token ? (
          view === 'dashboard' ? (
            // If a token exists, show the dashboard
            <Dashboard token={token} handleLogout={handleLogout} setView={setView} />
          ) : (
            // If a token exists, show the user profile
            <UserProfile token={token} handleLogout={handleLogout} setView={setView} />
          )
        ) : (
          // Otherwise, show the authentication component
          <Auth setToken={(newToken) => {
            setToken(newToken);
            localStorage.setItem('token', newToken);
            setView('dashboard'); //reset the view to the dashboard when logging in
          }} />
        )}
      </main>
    </div>
  );
}

export default App;
