package com.portal.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

import jakarta.annotation.PostConstruct;

/**
 * DB 스키마 생성 + 초기 시드 데이터.
 * (과거 존재했던 DatabaseInitConfig과의 이중 초기화/시드 불일치 문제를 정리하며
 *  이 클래스가 유일한 초기화 담당이 되었다.)
 */
@Configuration
public class DatabaseConfig {

    private static final Logger log = LoggerFactory.getLogger(DatabaseConfig.class);

    /** 데모 기본 계정 비밀번호(admin123/user123)의 bcrypt 해시 - DelegatingPasswordEncoder 형식 */
    private static final String PW_ADMIN = "{bcrypt}$2a$10$/aQm1gvJhFvjemV05JIqWOa3/F0qtMhMGlQEjT2k29QcGJAXF5VFe";
    private static final String PW_USER  = "{bcrypt}$2a$10$YleGBf7CE8jgba.zfprWQeHuFaKiquByS6ug8UeQVJDuwBwEcdkWq";

    private final JdbcTemplate jdbc;

    @Value("${portal.db.path}")
    private String dbPath;

    public DatabaseConfig(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @PostConstruct
    public void init() {
        log.info("Initializing DB: {}", dbPath);
        createTables();
        seedData();
        verify();
    }

    private void createTables() {
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS users (" +
            "  user_id      TEXT PRIMARY KEY," +
            "  username     TEXT UNIQUE NOT NULL," +
            "  password     TEXT NOT NULL," +
            "  role         TEXT NOT NULL DEFAULT 'USER'," +
            "  display_name TEXT," +
            "  email        TEXT," +
            "  enabled      INTEGER NOT NULL DEFAULT 1," +
            "  created_at   TEXT DEFAULT (datetime('now','localtime'))," +
            "  updated_at   TEXT DEFAULT (datetime('now','localtime'))" +
            ")"
        );

        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS apps (" +
            "  app_id      TEXT PRIMARY KEY," +
            "  app_name    TEXT NOT NULL," +
            "  app_url     TEXT NOT NULL," +
            "  app_icon    TEXT DEFAULT 'grid'," +
            "  app_type    TEXT NOT NULL DEFAULT 'iframe'," +
            "  description TEXT," +
            "  sort_order  INTEGER DEFAULT 0," +
            "  enabled     INTEGER NOT NULL DEFAULT 1," +
            "  roles       TEXT DEFAULT 'ALL'" +
            ")"
        );

        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS user_mdi_personalization (" +
            "  user_id    TEXT PRIMARY KEY," +
            "  config     TEXT NOT NULL DEFAULT '{}'," +
            "  updated_at TEXT DEFAULT (datetime('now','localtime'))" +
            ")"
        );

        log.info("Tables OK");
    }

    private void seedData() {
        Integer uc = jdbc.queryForObject("SELECT COUNT(*) FROM users", Integer.class);
        if (uc == null || uc == 0) {
            jdbc.update("INSERT INTO users (user_id,username,password,role,display_name,email,enabled) VALUES(?,?,?,?,?,?,?)",
                "usr_admin","admin",PW_ADMIN,"ADMIN","관리자","admin@portal.com",1);
            jdbc.update("INSERT INTO users (user_id,username,password,role,display_name,email,enabled) VALUES(?,?,?,?,?,?,?)",
                "usr_user1","user1",PW_USER,"USER","홍길동","user1@portal.com",1);
            jdbc.update("INSERT INTO users (user_id,username,password,role,display_name,email,enabled) VALUES(?,?,?,?,?,?,?)",
                "usr_user2","user2",PW_USER,"USER","이순신","user2@portal.com",1);
            log.info("Default users seeded");
        } else {
            // 레거시 평문/{noop} 비밀번호를 bcrypt로 보정 (기존 설치본 마이그레이션)
            jdbc.update("UPDATE users SET password=? WHERE username='admin' AND password IN ('admin123','{noop}admin123')", PW_ADMIN);
            jdbc.update("UPDATE users SET password=? WHERE username IN('user1','user2') AND password IN ('user123','{noop}user123')", PW_USER);
        }

        Integer ac = jdbc.queryForObject("SELECT COUNT(*) FROM apps", Integer.class);
        if (ac == null || ac == 0) {
            // {app_id, app_name, app_url, app_icon, app_type, description, sort_order, roles}
            Object[][] apps = {
                {"app_home",    "홈",        "/home",        "home",        "iframe","홈 대시보드",    1, "ALL"},
                {"app_service", "서비스",     "/service",     "settings",    "iframe","서비스 관리",    2, "ALL"},
                {"app_board",   "게시판",     "/board",       "list",        "iframe","공지사항 게시판", 3, "ALL"},
                {"app_report",  "리포트",     "/report",      "bar-chart",   "iframe","통계 리포트",    4, "ALL"},
                {"app_user",    "사용자관리",  "/admin/users", "users",       "iframe","사용자 관리",    5, "ADMIN"},
                {"app_mypage",  "마이페이지",  "/mypage",      "user",        "iframe","내 정보 관리",   6, "ALL"},
                {"app_help",    "도움말",     "/help",        "help-circle", "iframe","사용자 매뉴얼",  7, "ALL"},
            };
            for (Object[] a : apps) {
                jdbc.update(
                    "INSERT INTO apps (app_id,app_name,app_url,app_icon,app_type,description,sort_order,enabled,roles) " +
                    "VALUES (?,?,?,?,?,?,?,1,?)", a);
            }
            log.info("Default apps seeded");
        } else {
            // 레거시 .jsp URL → 실제 페이지 경로 동기화 (기본값 그대로인 경우만, 사용자 커스텀은 유지)
            jdbc.update("UPDATE apps SET app_url='/board'       WHERE app_id='app_board'  AND app_url='/board.jsp'");
            jdbc.update("UPDATE apps SET app_url='/report'      WHERE app_id='app_report' AND app_url='/report.jsp'");
            jdbc.update("UPDATE apps SET app_url='/admin/users' WHERE app_id='app_user'   AND app_url='/admin/users.jsp'");
            jdbc.update("UPDATE apps SET app_url='/mypage'      WHERE app_id='app_mypage' AND app_url='/mypage.jsp'");
            jdbc.update("UPDATE apps SET app_url='/help'        WHERE app_id='app_help'   AND app_url='/help.jsp'");
        }
    }

    private void verify() {
        Integer uc = jdbc.queryForObject("SELECT COUNT(*) FROM users", Integer.class);
        Integer ac = jdbc.queryForObject("SELECT COUNT(*) FROM apps",  Integer.class);
        log.info("DB verify => users:{}, apps:{}", uc, ac);
    }
}
