package com.portal.model;

public class User {
    private String  userId;
    private String  username;
    private String  password;
    private String  role;
    private String  displayName;
    private String  email;
    private boolean enabled;
    private String  createdAt;
    private String  updatedAt;

    public User() {}

    public String  getUserId()     { return userId; }
    public String  getUsername()   { return username; }
    public String  getPassword()   { return password; }
    public String  getRole()       { return role; }
    public String  getDisplayName(){ return displayName; }
    public String  getEmail()      { return email; }
    public boolean isEnabled()     { return enabled; }
    public String  getCreatedAt()  { return createdAt; }
    public String  getUpdatedAt()  { return updatedAt; }

    public void setUserId(String userId)          { this.userId = userId; }
    public void setUsername(String username)      { this.username = username; }
    public void setPassword(String password)      { this.password = password; }
    public void setRole(String role)              { this.role = role; }
    public void setDisplayName(String displayName){ this.displayName = displayName; }
    public void setEmail(String email)            { this.email = email; }
    public void setEnabled(boolean enabled)       { this.enabled = enabled; }
    public void setCreatedAt(String createdAt)    { this.createdAt = createdAt; }
    public void setUpdatedAt(String updatedAt)    { this.updatedAt = updatedAt; }
}
