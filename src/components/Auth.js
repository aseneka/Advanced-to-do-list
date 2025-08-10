import React, { useState } from 'react';
import axios from 'axios';
import './Auth.css';

const Auth = ({ setToken }) => {
    const [isLogin, setIsLogin] = useState(true);
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [message, setMessage] = useState({ text: '', type: ''});

    const handleSubmit = async (e) => {
        e.preventDefault();
        const url = isLogin ? 'http://localhost:5000/login' : 'http://localhost:5000/register';

        try {
            const response = await axios.post(url, { username, password });

            if (isLogin) {
                // If login is successful, store the token and set the state
                setToken(response.data.token);
                setMessage({text: 'Login Successful!', type: 'success'});
            } else {
                setMessage({text: 'Registration successful! Please log in.', type: 'success'});
                setIsLogin(true); // Switch to login form after successful registration
            }
        } catch (error) {
            setMessage({text: error.response.data.message || 'An error occurred.', type: 'error'});
        }
    };

    return (
        <div className="auth-container"> 
            <div className="auth-card">
                <h2>{isLogin ? 'Login' : 'Register'}</h2>
                <form onSubmit={handleSubmit}>
                    <div className="form-group">
                        <label>Username:</label>
                        <input className="Auth-inputs" 
                            type="text"
                            value={username}
                            onChange={(e) => setUsername(e.target.value)}
                            required
                        />
                    </div>
                    <div className="form-group">
                        <label>Password:</label>
                        <input className="Auth-inputs"
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            required
                        />
                    </div>
                    <button type="submit" className="auth-button">
                        {isLogin ? 'Login' : 'Register'}
                    </button>
                </form>
                <div className="auth-footer">
                    <button onClick={() => setIsLogin(!isLogin)} className="auth-reg">
                        {isLogin ? 'Need an account? Register' : 'Already have an account? Login'}
                    </button>
                </div>

                {message.text && <p className={`message ${message.type}`}>{message.text}</p>}
            </div> 
        </div>
    );
};

export default Auth;