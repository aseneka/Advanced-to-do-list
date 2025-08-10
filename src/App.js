import React, { useState } from 'react';
import Auth from './components/Auth';
import Dashboard from './components/Dashboard';

function App() {
  const [token, setToken] = useState(localStorage.getItem('token') || null);

  const handleLogout = () => {
    setToken(null);
    localStorage.removeItem('token');
  };

  return (
    <div className="App">
      <h1>Flicks To-Do List</h1>
      {token ? (
        // If a token exists, show the dashboard
        <Dashboard token={token} handleLogout={handleLogout} />
      ) : (
        // Otherwise, show the authentication component
        <Auth setToken={(newToken) => {
          setToken(newToken);
          localStorage.setItem('token', newToken);
        }} />
      )}
    </div>
  );
}

export default App;
