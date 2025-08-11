import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './Dashboard.css';

const Dashboard = ({ token, handleLogout, setView }) => {
    const [tasks, setTasks] = useState([]);
    const [messages, setMessages] = useState('');
    const [newTask, setNewTask] = useState({ 
        title: '', 
        description: '', 
        priority: 'low',
        due_date: ''
    });
    const [newTag, setNewTag] = useState(''); //state for new tag input

    // --- Filtering and Sorting States ---
    const [filter, setFilter] = useState('all');
    const [sortBy, setSortBy] = useState('created_at');
    const [sortOrder, setSortOrder] = useState('desc');

    const fetchTasks = async () => {
        try {
            //building the query parameters
            let url = 'http://localhost:5000/tasks';
            const params = [];
            if (filter !== 'all') {
                params.push(`priority=${filter}`);
            }
            params.push(`sort_by=${sortBy}`);
            params.push(`sort_order=${sortOrder}`);

            if (params.length > 0) {
                url += '?' + params.join('&');
            }

            const response = await axios.get(url, {
                headers: { 'x-access-token': token }
            });
            setTasks(response.data);
            setMessages({ text: '', type: ''});
        } catch (error) {
            // The 'error' object contains the response data from the server, if available
            if (error.response) {
                setMessages({text: error.response.data.message || 'Failed to fetch tasks.', type: 'error'});
            } else {
                setMessages({text: 'Network error or server is down.', type: 'error'});
            }
            setTasks([]); //ensures the task list is empty if there's an error
        }
    };


    useEffect(() => {
        if (token) {
            fetchTasks();
        }
    }, [token, filter, sortBy, sortOrder]); //re-fetch tasks when these states change

    const handleAddTask = async (e) => {
        e.preventDefault();
        try {
            const taskData = {
                ...newTask,
                tags: newTag.split(',').map(tag => tag.trim()).filter(tag => tag)
            };

            await axios.post('http://localhost:5000/tasks', taskData, {
                headers: { 'x-access-token': token }
            });
            //setMessages({text: 'Task added successfully!', type: 'success'});
            setNewTask({ title: '', description: '', priority: 'low', due_date: '' });
            setNewTag(''); //reset the new tag input
            fetchTasks(); // refresh the task list
        } catch (error) {
            if (error.response) {
                setMessages({text: error.response.data.message || 'Failed to add task.', type: 'error'});
            } else {
                setMessages({text: 'Network error or server is down.', type: 'error'});
            }
        }
    };

    const handleDeleteTask = async (taskId) => {
        try {
            await axios.delete(`http://localhost:5000/tasks/${taskId}`, {
                headers: { 'x-access-token': token }
            });
            //setMessages({text: 'Task deleted successfully!', type: 'success'});
            fetchTasks();
        } catch (error) {
            setMessages({text: error.response.data.message || 'Failed to delete task.', type: 'error'});
        }
    };

    const handleToggleComplete = async (taskId, isCompleted) => {
        try {
            await axios.put(`http://localhost:5000/tasks/${taskId}`, {
                is_completed: !isCompleted
            }, { headers: { 'x-access-token': token } });
            fetchTasks();
        } catch (error) {
            setMessages({text: error.response.data.message || 'Failed to update task.', type: 'error'});
        }
    };

    const handleInputChange = (e) => {
        const { name, value } = e.target;
        setNewTask(prevState => ({ ...prevState, [name]: value }));
    };

    return (
        <div className="dashboard-container">
            <header className="dashboard-header">
                <h2>Welcome to your Dashboard</h2>
                <div className="dashboard-actions">
                    <button onClick={() => setView('profile')} className="profile-button">View Profile</button>
                    <button onClick={handleLogout} className="logout-button">Logout</button>
                </div>
            </header>

            {messages.text && <p className={`message ${messages.type}`}>{messages.text}</p>}

            <div className="task-management">
                {/* Task Creation Form*/}
                <div className="task-form-card">
                    <h3>Add a New Task</h3>
                    <form onSubmit={handleAddTask} className="task-form">
                        <input
                            type="text"
                            name="title"
                            placeholder="Task Title"
                            value={newTask.title}
                            onChange={handleInputChange}
                            required
                        />
                        <textarea
                            name="description"
                            placeholder="Description (optional)"
                            value={newTask.description}
                            onChange={handleInputChange}
                            required
                        ></textarea>
                        <select
                            name="priority"
                            value={newTask.priority}
                            onChange={handleInputChange}
                        >
                            <option value="low">Low</option>
                            <option value="medium">Medium</option>
                            <option value="high">High</option>
                        </select>
                        <input
                            type="date"
                            name="due_date"
                            value={newTask.due_date}
                            onChange={handleInputChange}
                            required
                        />
                        <input
                            type="text"
                            name="tags"
                            placeholder="Tags (comma-separated, e.g. 'work, personal, urgent')"
                            value={newTag}
                            onChange={(e) => setNewTag(e.target.value)}
                        />
                        <button type="submit" className="add-task-button">Add Task</button>
                    </form>
                </div>

                {/* Task List */}
            <div className="task-list-card">
                <div className="task-controls">
                    <div className="filter-group">
                        <label>Filter by Priority:</label>
                        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                            <option value="all">All</option>
                            <option value="low">Low</option>        
                            <option value="medium">Medium</option>
                            <option value="high">High</option>
                        </select>
                    </div>
                    <div className="sort-group">
                        <label>Sort by:</label> 
                        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                            <option value="created_at">Creation Date</option>
                            <option value="due_date">Due Date</option>
                            <option value="priority">Priority</option>
                        </select>
                    </div>
                    <div className="sort-group">
                        <label>Sort order:</label>
                        <select value={sortOrder} onChange={(e) => setSortOrder(e.target.value)}>
                            <option value="asc">Ascending</option>
                            <option value="desc">Descending</option>
                        </select>
                    </div>
                </div>
                <h3>My To-Do List</h3>
                {tasks.length > 0 ? (
                    <ul className="task-list">
                        {tasks.map(task => (
                            <li key={task.id} className={`task-item ${task.is_completed ? 'completed' : ''}`}>
                                <div className="task-info">
                                    <span className="task-title">{task.title}</span>
                                    <span className="task-description">{task.description}</span>
                                    <span className={`task-priority priority-${task.priority}`}>{task.priority}</span>
                                    <div className="task-tags">
                                        {task.tags.map((tag, index)  => (
                                            <span key={index} className="tag-label">{tag}</span>
                                        ))}
                                    </div>
                                </div>
                                <div className="task-actions">
                                    <button onClick={() => handleToggleComplete(task.id, task.is_completed)} className="complete-button">
                                        {task.is_completed ? 'Undo' : 'Complete'}
                                    </button>
                                    <button onClick={() => handleDeleteTask(task.id)} className="delete-button">
                                        Delete
                                    </button>
                                </div>
                            </li>
                        ))}
                    </ul>
                ) : (
                    <p className= "no-tasks">No tasks found. Add a new task to get started!</p>
                )}
                </div>
            </div>
        </div> 
    );
};

export default Dashboard;