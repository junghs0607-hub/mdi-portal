package com.portal.service;

import com.portal.model.App;
import com.portal.repository.AppRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class AppService {

    private final AppRepository appRepository;

    public AppService(AppRepository appRepository) {
        this.appRepository = appRepository;
    }

    public List<App> getAppsForUser(String role) {
        return appRepository.findByRole(role);
    }

    public List<App> getAllApps() {
        return appRepository.findAllEnabled();
    }
}
