package com.portal.filter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

/**
 * Spring Security 6의 지연(lazy) CSRF 토큰을 강제로 활성화해서
 * XSRF-TOKEN 쿠키가 응답마다 발급되도록 한다 (SPA + fetch 공식 패턴).
 * 프론트(api.js)는 이 쿠키를 읽어 X-XSRF-TOKEN 헤더로 돌려보낸다.
 */
public class CsrfCookieFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        Object attr = request.getAttribute(CsrfToken.class.getName());
        if (attr == null) {
            attr = request.getAttribute("_csrf");
        }
        if (attr instanceof CsrfToken token) {
            token.getToken(); // 토큰 값 렌더링 → 쿠키 발급 트리거
        }
        chain.doFilter(request, response);
    }
}
