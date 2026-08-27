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
import org.springframework.security.core.GrantedAuthority;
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

    /* ── 내 정보 ─────────────────────────────── */

    @GetMapping("/me")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getMe(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        return userService.findByUserId(auth.getName())
            .map(u -> ResponseEntity.ok(ApiResponse.ok(toUserMap(u))))
            .orElseGet(() -> ResponseEntity.status(404).body(ApiResponse.error("User not found")));
    }

    /** 마이페이지 프로필 수정 (이름/이메일만) */
    @PutMapping("/me")
    public ResponseEntity<ApiResponse<Map<String, Object>>> updateMe(
            Authentication auth,
            @RequestBody Map<String, String> body) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String displayName = body.get("displayName");
        String email       = body.getOrDefault("email", "");
        if (displayName == null || displayName.isBlank() || displayName.trim().length() > 50) {
            return badRequest("이름은 1~50자여야 합니다.");
        }
        if (!validEmail(email)) {
            return badRequest("이메일 형식이 올바르지 않습니다.");
        }
        try {
            User u = userService.updateProfile(auth.getName(), displayName.trim(), email.trim());
            return ResponseEntity.ok(ApiResponse.ok(toUserMap(u), "저장되었습니다."));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(404).body(ApiResponse.error(e.getMessage()));
        }
    }

    /* ── 앱 ──────────────────────────────────── */

    @GetMapping("/apps")
    public ResponseEntity<ApiResponse<List<App>>> getApps(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) {
            return ResponseEntity.status(401).body(ApiResponse.error("Unauthorized"));
        }
        String userId = auth.getName();
        String role   = userService.findByUserId(userId).map(User::getRole).orElse("USER");
        return ResponseEntity.ok(ApiResponse.ok(appService.getAppsForUser(role)));
    }

    /* ── 관리자 - 사용자 관리 ─────────────────── */

    @GetMapping("/admin/users")
    public ResponseEntity<ApiResponse<List<Map<String, Object>>>> listUsers(Authentication auth) {
        if (!isAdmin(auth)) {
            return ResponseEntity.status(403).body(ApiResponse.error("권한이 없습니다."));
        }
        List<Map<String, Object>> users = userService.listUsers().stream()
            .map(this::toUserMap)
            .toList();
        return ResponseEntity.ok(ApiResponse.ok(users));
    }

    @PutMapping("/admin/users/{userId}")
    public ResponseEntity<ApiResponse<Map<String, Object>>> updateUser(
            Authentication auth,
            @PathVariable String userId,
            @RequestBody Map<String, Object> body) {
        if (!isAdmin(auth)) {
            return ResponseEntity.status(403).body(ApiResponse.error("권한이 없습니다."));
        }
        String role       = String.valueOf(body.getOrDefault("role", ""));
        Object enabledObj = body.get("enabled");
        String displayName = String.valueOf(body.getOrDefault("displayName", ""));
        String email       = body.get("email") == null ? "" : String.valueOf(body.get("email"));

        if (!"ADMIN".equals(role) && !"USER".equals(role)) {
            return badRequest("role은 ADMIN 또는 USER여야 합니다.");
        }
        if (!(enabledObj instanceof Boolean)) {
            return badRequest("enabled는 boolean이어야 합니다.");
        }
        if (displayName.isBlank() || displayName.trim().length() > 50) {
            return badRequest("이름은 1~50자여야 합니다.");
        }
        if (!validEmail(email)) {
            return badRequest("이메일 형식이 올바르지 않습니다.");
        }

        boolean enabled = (Boolean) enabledObj;
        User existing = userService.findAnyByUserId(userId).orElse(null);
        if (existing == null) {
            return ResponseEntity.status(404).body(ApiResponse.error("사용자를 찾을 수 없습니다: " + userId));
        }
        // 자기 자신의 역할/활성화는 실수로 관리자 접근을 잃게 만들 수 있으므로 금지
        if (userId.equals(auth.getName())
                && (!existing.getRole().equals(role) || existing.isEnabled() != enabled)) {
            return badRequest("자기 자신의 역할/활성 상태는 변경할 수 없습니다.");
        }

        try {
            User u = userService.updateAccount(userId, role, enabled, displayName.trim(), email.trim());
            log.info("User updated by admin: {} -> role={}, enabled={}", userId, role, enabled);
            return ResponseEntity.ok(ApiResponse.ok(toUserMap(u), "저장되었습니다."));
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(404).body(ApiResponse.error(e.getMessage()));
        }
    }

    /* ── 개인화 ──────────────────────────────── */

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
        return ResponseEntity.ok(ApiResponse.ok("저장되었습니다.", null));
    }

    /* ── 헬퍼 ────────────────────────────────── */

    private boolean isAdmin(Authentication auth) {
        if (auth == null || !auth.isAuthenticated()) return false;
        for (GrantedAuthority a : auth.getAuthorities()) {
            if ("ROLE_ADMIN".equals(a.getAuthority())) return true;
        }
        return false;
    }

    /** 비밀번호 등 민감 필드 제외 */
    private Map<String, Object> toUserMap(User u) {
        Map<String, Object> m = new HashMap<>();
        m.put("userId",      u.getUserId());
        m.put("username",    u.getUsername());
        m.put("displayName", u.getDisplayName());
        m.put("email",       u.getEmail());
        m.put("role",        u.getRole());
        m.put("enabled",     u.isEnabled());
        return m;
    }

    private static boolean validEmail(String email) {
        if (email == null) return false;
        String e = email.trim();
        return e.isEmpty() || (e.length() <= 100 && e.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"));
    }

    private <T> ResponseEntity<ApiResponse<T>> badRequest(String message) {
        return ResponseEntity.badRequest().body(ApiResponse.error(message));
    }
}
