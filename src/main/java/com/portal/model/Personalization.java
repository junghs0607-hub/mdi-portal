package com.portal.model;

public class Personalization {
    private String userId;
    private String config;
    private String updatedAt;

    public Personalization() {}

    public Personalization(String userId, String config) {
        this.userId = userId;
        this.config = config;
    }

    public String getUserId()   { return userId; }
    public String getConfig()   { return config; }
    public String getUpdatedAt(){ return updatedAt; }

    public void setUserId(String userId)     { this.userId = userId; }
    public void setConfig(String config)     { this.config = config; }
    public void setUpdatedAt(String updatedAt){ this.updatedAt = updatedAt; }
}
