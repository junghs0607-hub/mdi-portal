package com.portal.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.portal.model.ApiResponse;
import com.portal.model.App;
import com.portal.model.User;
import com.portal.service.AppService;
import com.portal.service.PersonalizationService;
import com.portal.service.UserService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class ApiController {

    private static final Logger log = LoggerFactory.getLogger(ApiController.class);

    private final UserService            userService;
    private final AppService             appService;
    private final PersonalizationService personalizationService;
    private final ObjectMapper           objectMapper;

    public ApiController(UserService userService,
                         AppService appService,
                         PersonalizationService personalizationService,
                         ObjectMapper objectMapper) {
        this.userService            = userService;
        this.appService             = appService;
        this.personalizationService = personalizationService;
        this.objectMapper           = objectMapper;
    }

    @GetMapping("/health")
    public ResponseEntity<ApiResponse<String>> health() {
        return ResponseEntity.ok(ApiResponse.ok("OK"));
    }

    @GetMapping("/me")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getMe(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String userId = auth.getName(); // userId (CustomUserDetailsService에서 설정)
        log.debug("/api/me userId={}", userId);

        return userService.findByUserId(userId)
            .map(user -> {
                Map<String, Object> data = new HashMap<>();
                data.put("userId",      user.getUserId());
                data.put("username",    user.getUsername());
                data.put("displayName", user.getDisplayName());
                data.put("email",       user.getEmail());
                data.put("role",        user.getRole());
                return ResponseEntity.ok(ApiResponse.ok(data));
            })
            .orElseGet(() -> {
                log.warn("/api/me user not found: {}", userId);
                return ResponseEntity.status(404).body(ApiResponse.error("User not found"));
            });
    }

    @GetMapping("/apps")
    public ResponseEntity<ApiResponse<List<App>>> getApps(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String userId = auth.getName();
        String role   = userService.findByUserId(userId).map(User::getRole).orElse("USER");
        log.debug("/api/apps userId={} role={}", userId, role);
        return ResponseEntity.ok(ApiResponse.ok(appService.getAppsForUser(role)));
    }

    @GetMapping("/personalization")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getPersonalization(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String userId = auth.getName();
        String raw    = personalizationService.getRawConfig(userId);
        try {
            @SuppressWarnings("unchecked")
            Map<String, Object> map = objectMapper.readValue(raw, Map.class);
            return ResponseEntity.ok(ApiResponse.ok(map));
        } catch (Exception e) {
            return ResponseEntity.ok(ApiResponse.ok(new HashMap<>()));
        }
    }

    @PutMapping("/personalization")
    public ResponseEntity<ApiResponse<Void>> savePersonalization(
            Authentication auth,
            @RequestBody String configJson) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String userId = auth.getName();
        personalizationService.saveConfigRaw(userId, configJson);
        log.debug("/api/personalization saved userId={}", userId);
        return ResponseEntity.ok(ApiResponse.ok("저장되었습니다.", null));
    }
}
