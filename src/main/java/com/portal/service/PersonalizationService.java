package com.portal.service;

import com.portal.model.Personalization;
import com.portal.repository.PersonalizationRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class PersonalizationService {

    private static final Logger log = LoggerFactory.getLogger(PersonalizationService.class);
    private final PersonalizationRepository repo;

    public PersonalizationService(PersonalizationRepository repo) {
        this.repo = repo;
    }

    public String getRawConfig(String userId) {
        return repo.findByUserId(userId)
            .map(Personalization::getConfig)
            .orElse("{}");
    }

    public void saveConfigRaw(String userId, String configJson) {
        try {
            repo.upsert(new Personalization(userId, configJson));
        } catch (Exception e) {
            log.error("Failed to save personalization for userId={}", userId, e);
            throw new RuntimeException("Failed to save personalization", e);
        }
    }
}
