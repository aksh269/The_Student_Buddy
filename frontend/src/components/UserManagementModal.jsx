import { useState, useEffect } from "react";
import { listUsers, createNewUser, deleteUser } from "../api/client.js";

export default function UserManagementModal({ isOpen, onClose, currentUser }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Create User Form State
  const [newUsername, setNewUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState("user");
  const [newEmail, setNewEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      loadUsers();
      setError("");
      setSuccessMsg("");
    }
  }, [isOpen]);

  const loadUsers = async () => {
    setLoading(true);
    try {
      const fetched = await listUsers();
      setUsers(fetched);
    } catch (err) {
      setError(err.message || "Failed to load users");
    } finally {
      setLoading(false);
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newUsername.trim() || !newPassword) return;

    setSubmitting(true);
    setError("");
    setSuccessMsg("");

    try {
      await createNewUser({
        username: newUsername.trim(),
        password: newPassword,
        role: newRole,
        email: newEmail.trim(),
      });
      setSuccessMsg(`User '${newUsername}' successfully created!`);
      setNewUsername("");
      setNewPassword("");
      setNewEmail("");
      setNewRole("user");
      await loadUsers();
    } catch (err) {
      setError(err.message || "Failed to create user");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteUser = async (user) => {
    if (user.id === currentUser?.id) {
      alert("You cannot delete your own active account.");
      return;
    }
    if (!confirm(`Are you sure you want to permanently delete user '${user.username}'?`)) {
      return;
    }

    setError("");
    try {
      await deleteUser(user.id);
      setSuccessMsg(`User '${user.username}' deleted.`);
      await loadUsers();
    } catch (err) {
      setError(err.message || "Failed to delete user");
    }
  };

  if (!isOpen) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-dialog user-mgmt-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-wrap">
            <span className="modal-badge-icon">👥</span>
            <h2>User Management & Access Control</h2>
          </div>
          <button className="modal-close-btn" onClick={onClose} title="Close">
            ×
          </button>
        </div>

        <div className="user-mgmt-body">
          {error && <div className="form-error-banner">{error}</div>}
          {successMsg && <div className="form-success-banner">{successMsg}</div>}

          {/* New User Creation Card */}
          <div className="mgmt-card new-user-card">
            <h3>Add New User</h3>
            <form onSubmit={handleCreateUser} className="new-user-form">
              <div className="form-row">
                <div className="form-group">
                  <label>Username</label>
                  <input
                    type="text"
                    value={newUsername}
                    onChange={(e) => setNewUsername(e.target.value)}
                    placeholder="e.g. rajesh_sharma"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Password</label>
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Min 4 characters"
                    required
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Role</label>
                  <select value={newRole} onChange={(e) => setNewRole(e.target.value)}>
                    <option value="user">Student / General User</option>
                    <option value="admin">Administrator (Vector DB Access)</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Email (Optional)</label>
                  <input
                    type="email"
                    value={newEmail}
                    onChange={(e) => setNewEmail(e.target.value)}
                    placeholder="student@dau.ac.in"
                  />
                </div>
              </div>

              <button type="submit" className="btn-primary" disabled={submitting}>
                {submitting ? "Adding…" : "Create Account"}
              </button>
            </form>
          </div>

          {/* Existing Users Table */}
          <div className="mgmt-card user-list-card">
            <div className="user-list-header">
              <h3>Registered Users ({users.length})</h3>
              <button className="btn-small-refresh" onClick={loadUsers} title="Refresh">
                🔄 Refresh
              </button>
            </div>

            {loading ? (
              <div className="loading-spinner-wrap">Loading users…</div>
            ) : (
              <div className="users-table-wrap">
                <table className="users-table">
                  <thead>
                    <tr>
                      <th>Username</th>
                      <th>Role</th>
                      <th>Email</th>
                      <th>Created</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id} className={u.id === currentUser?.id ? "current-user-row" : ""}>
                        <td className="user-name-cell">
                          <strong>{u.username}</strong>
                          {u.id === currentUser?.id && <span className="you-badge">You</span>}
                        </td>
                        <td>
                          <span className={`role-badge ${u.role === "admin" ? "role-admin" : "role-user"}`}>
                            {u.role === "admin" ? "Admin" : "Student"}
                          </span>
                        </td>
                        <td>{u.email || "—"}</td>
                        <td>{u.created_at ? u.created_at.slice(0, 10) : "—"}</td>
                        <td>
                          {u.id !== currentUser?.id && (
                            <button
                              className="btn-danger-small"
                              onClick={() => handleDeleteUser(u)}
                              title="Delete user"
                            >
                              Delete
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="modal-footer">
          <button className="btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
