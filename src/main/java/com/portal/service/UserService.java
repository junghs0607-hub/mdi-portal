package com.portal.service;

import com.portal.model.User;
import com.portal.repository.UserRepository;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Optional;

@Service
public class UserService {

    private final UserRepository userRepository;

    public UserService(UserRepository userRepository) {
        this.userRepository = userRepository;
    }

    public Optional<User> findByUserId(String userId) {
        return userRepository.findByUserId(userId);
    }

    /** 활성/비활성 무관 (관리자용) */
    public Optional<User> findAnyByUserId(String userId) {
        return userRepository.findAnyByUserId(userId);
    }

    public List<User> listUsers() {
        return userRepository.findAll();
    }

    /** 마이페이지 - 이름/이메일만 변경 (역할/비밀번호 불가) */
    public User updateProfile(String userId, String displayName, String email) {
        User user = userRepository.findAnyByUserId(userId)
            .orElseThrow(() -> new IllegalArgumentException("사용자를 찾을 수 없습니다: " + userId));
        user.setDisplayName(displayName);
        user.setEmail(email);
        userRepository.updateProfile(user);
        return user;
    }

    /** 관리자 - 역할/활성/이름/이메일 변경 */
    public User updateAccount(String userId, String role, boolean enabled, String displayName, String email) {
        User user = userRepository.findAnyByUserId(userId)
            .orElseThrow(() -> new IllegalArgumentException("사용자를 찾을 수 없습니다: " + userId));
        user.setRole(role);
        user.setEnabled(enabled);
        user.setDisplayName(displayName);
        user.setEmail(email);
        userRepository.updateAccount(user);
        return user;
    }
}
