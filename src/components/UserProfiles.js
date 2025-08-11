import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './UserProfile.css';

const UserProfile = ({ token, handleLogout, setView }) => {
    const [profile, setProfile] = useState({
        full_name: '',
        avatar_url: ''
    });
    const [messages, setMessages] = useState({ text: '', type: ''});

    useEffect(() => {
        const fetchProfile = async () => {
            try {
                const response = await axios.get('http://localhost:5000/profile', {
                    headers: { 'x-access-token': token }
                });
                setProfile(response.data);
            } catch (error) {
                if (error.response) {
                    setMessages({text: error.response.data.message || 'Failed to fetch profile.', type: 'error'});
                } else {
                    setMessages({text: 'Network error or server is down.', type: 'error'});
                }
            }
        };
        fetchProfile();
    }, [token]);

    const handleUpdateProfile = async (e) => {
        e.preventDefault();
        try {
            await axios.put('http://localhost:5000/profile', profile, {
                headers: { 'x-access-token': token }
            });
            setMessages({text: 'Profile updated successfully!', type: 'success'});
        } catch (error) {
            if (error.response) {
                setMessages({text: error.response.data.message || 'Failed to update profile.', type: 'error'});
            } else {
                setMessages({text: 'Network error or server is down.', type: 'error'});
            }
        }
    };
    
    const handleInputChange = (e) => {
        const { name, value } = e.target;
        setProfile(prevProfile => ({ ...prevProfile, [name]: value }));
    };

    return (
        <div className="profile-container">
            <header className="profile-header">
                <h2>User Profile</h2>
                <button onClick={() => setView('dashboard')} className="back-button">Back to Dashboard</button>
            </header>

            {messages.text && <p className={`message ${messages.type}`}>{messages.text}</p>}

            <div className="profile-card">
                <img src={profile.avatar_url} alt="User Avatar" className="profile-avatar" />

                <form onSubmit={handleUpdateProfile} className="profile-form">
                    <div className="form-group">
                        <label>Full Name:</label>
                        <input
                            type="text"
                            name="full_name"
                            value={profile.full_name}
                            onChange={handleInputChange}
                        />
                    </div>
                    <div className="form-group">
                        <label>Avatar URL:</label>
                        <input
                            type="text"
                            name="avatar_url"
                            value={profile.avatar_url}
                            onChange={handleInputChange}
                        />
                    </div>
                    <button type="submit" className="profile-button">Update Profile</button>
                </form>
            </div>
            <button onClick={handleLogout} className="logout-button">Logout</button>
        </div>
    );
};

export default UserProfile;