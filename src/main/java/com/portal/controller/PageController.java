package com.portal.controller;

import com.portal.model.User;
import com.portal.service.UserService;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

/** 포털 셸(/)과 iframe 안에 로드되는 내부 앱 페이지들 */
@Controller
public class PageController {

    private final UserService userService;

    public PageController(UserService userService) {
        this.userService = userService;
    }

    @GetMapping("/")
    public String index() {
        return "index";
    }

    @GetMapping("/login")
    public String login() {
        return "login";
    }

    /* ── 내부 앱 페이지 (MDI iframe 안에서 로드) ── */

    @GetMapping("/home")
    public String home(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/home";
    }

    @GetMapping("/service")
    public String service(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/service";
    }

    @GetMapping("/board")
    public String board(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/board";
    }

    @GetMapping("/report")
    public String report(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/report";
    }

    @GetMapping("/mypage")
    public String mypage(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/mypage";
    }

    @GetMapping("/help")
    public String help(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/help";
    }

    @GetMapping("/admin/users")
    public String adminUsers(Authentication auth, Model model) {
        fillUser(auth, model);
        return "app/users";
    }

    private void fillUser(Authentication auth, Model model) {
        if (auth == null) return;
        userService.findByUserId(auth.getName()).ifPresent(u -> {
            model.addAttribute("userId",      u.getUserId());
            model.addAttribute("username",    u.getUsername());
            model.addAttribute("displayName", u.getDisplayName());
            model.addAttribute("email",       u.getEmail());
            model.addAttribute("role",        u.getRole());
        });
    }
}
