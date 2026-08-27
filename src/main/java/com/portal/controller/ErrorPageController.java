package com.portal.controller;

import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.web.servlet.error.ErrorController;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
public class ErrorPageController implements ErrorController {

    private static final Logger log = LoggerFactory.getLogger(ErrorPageController.class);

    @RequestMapping("/error")
    public String handleError(HttpServletRequest req,
                              HttpServletResponse res,
                              Model model) {

        int    status  = getStatus(req);
        String message = getAttribute(req, RequestDispatcher.ERROR_MESSAGE);
        String uri     = getAttribute(req, RequestDispatcher.ERROR_REQUEST_URI);

        log.warn("Error: status={} uri={} msg={}", status, uri, message);

        res.setStatus(status);

        // API / XHR 요청이면 JSON
        String accept = req.getHeader("Accept");
        String xhr    = req.getHeader("X-Requested-With");
        String reqUri = uri != null ? uri : req.getRequestURI();

        if ("XMLHttpRequest".equals(xhr) ||
            reqUri.startsWith("/api/") ||
            (accept != null && accept.contains("application/json"))) {
            res.setContentType(MediaType.APPLICATION_JSON_VALUE + ";charset=UTF-8");
            try {
                res.getWriter().write(
                    "{\"success\":false,\"status\":" + status + ",\"message\":\"" +
                    esc(message != null ? message : "error") + "\"}"
                );
            } catch (Exception ignored) {}
            return null;
        }

        model.addAttribute("status",  status);
        model.addAttribute("message", message != null ? message : "");
        model.addAttribute("path",    uri != null ? uri : "");

        // 상태별 전용 템플릿 → 없으면 기본 error
        return switch (status) {
            case 400 -> "error/400";
            case 401 -> "error/401";
            case 403 -> "error/403";
            case 404 -> "error/404";
            case 500 -> "error/500";
            default  -> "error/generic";
        };
    }

    private int getStatus(HttpServletRequest req) {
        Object code = req.getAttribute(RequestDispatcher.ERROR_STATUS_CODE);
        if (code == null) return 500;
        try { return Integer.parseInt(code.toString()); }
        catch (NumberFormatException e) { return 500; }
    }

    private String getAttribute(HttpServletRequest req, String name) {
        Object v = req.getAttribute(name);
        return v != null ? v.toString() : null;
    }

    private String esc(String s) {
        return s.replace("\\","\\\\").replace("\"","\\\"")
                .replace("\n","\\n").replace("\r","\\r");
    }
}
