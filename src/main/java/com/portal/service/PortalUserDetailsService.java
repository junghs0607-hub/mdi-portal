package com.portal.service;

import com.portal.model.User;
import com.portal.repository.UserRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.*;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class PortalUserDetailsService implements UserDetailsService {

    private static final Logger log = LoggerFactory.getLogger(PortalUserDetailsService.class);
    private final UserRepository repo;

    public PortalUserDetailsService(UserRepository repo) { this.repo = repo; }

    @Override
    public UserDetails loadUserByUsername(String username) throws UsernameNotFoundException {
        log.debug("loadUserByUsername: {}", username);
        User user = repo.findByUsername(username)
            .orElseThrow(() -> new UsernameNotFoundException("Not found: " + username));

        return org.springframework.security.core.userdetails.User
            .withUsername(user.getUserId())          // principal = userId
            .password(user.getPassword())
            .authorities(List.of(new SimpleGrantedAuthority("ROLE_" + user.getRole())))
            .disabled(!user.isEnabled())
            .accountExpired(false)
            .accountLocked(false)
            .credentialsExpired(false)
            .build();
    }
}
