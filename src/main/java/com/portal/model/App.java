package com.portal.model;

public class App {
    private String  appId;
    private String  appName;
    private String  appUrl;
    private String  appIcon;
    private String  appType;
    private String  description;
    private int     sortOrder;
    private boolean enabled;
    private String  roles;

    public App() {}

    public String  getAppId()      { return appId; }
    public String  getAppName()    { return appName; }
    public String  getAppUrl()     { return appUrl; }
    public String  getAppIcon()    { return appIcon; }
    public String  getAppType()    { return appType; }
    public String  getDescription(){ return description; }
    public int     getSortOrder()  { return sortOrder; }
    public boolean isEnabled()     { return enabled; }
    public String  getRoles()      { return roles; }

    public void setAppId(String appId)           { this.appId = appId; }
    public void setAppName(String appName)       { this.appName = appName; }
    public void setAppUrl(String appUrl)         { this.appUrl = appUrl; }
    public void setAppIcon(String appIcon)       { this.appIcon = appIcon; }
    public void setAppType(String appType)       { this.appType = appType; }
    public void setDescription(String description){ this.description = description; }
    public void setSortOrder(int sortOrder)      { this.sortOrder = sortOrder; }
    public void setEnabled(boolean enabled)      { this.enabled = enabled; }
    public void setRoles(String roles)           { this.roles = roles; }
}
