package com.portal.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

import jakarta.annotation.PostConstruct;

@Configuration
public class DatabaseInitConfig {

    private static final Logger log = LoggerFactory.getLogger(DatabaseInitConfig.class);
    private final JdbcTemplate jdbc;

    public DatabaseInitConfig(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @PostConstruct
    public void init() {
        createTables();
        seedData();
    }

    private void createTables() {
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS users(" +
            " user_id TEXT PRIMARY KEY," +
            " username TEXT UNIQUE NOT NULL," +
            " password TEXT NOT NULL," +
            " role TEXT NOT NULL DEFAULT 'USER'," +
            " display_name TEXT," +
            " email TEXT," +
            " enabled INTEGER NOT NULL DEFAULT 1," +
            " created_at TEXT DEFAULT(datetime('now','localtime'))," +
            " updated_at TEXT DEFAULT(datetime('now','localtime'))" +
            ")"
        );
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS apps(" +
            " app_id TEXT PRIMARY KEY," +
            " app_name TEXT NOT NULL," +
            " app_url TEXT NOT NULL," +
            " app_icon TEXT DEFAULT 'grid'," +
            " app_type TEXT NOT NULL DEFAULT 'iframe'," +
            " description TEXT," +
            " sort_order INTEGER DEFAULT 0," +
            " enabled INTEGER NOT NULL DEFAULT 1," +
            " roles TEXT DEFAULT 'ALL'" +
            ")"
        );
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS user_mdi_personalization(" +
            " user_id TEXT PRIMARY KEY," +
            " config TEXT NOT NULL DEFAULT '{}'," +
            " updated_at TEXT DEFAULT(datetime('now','localtime'))" +
            ")"
        );
        log.info("[DB] tables OK");
    }

    private void seedData() {
        Integer uc = jdbc.queryForObject("SELECT COUNT(*) FROM users", Integer.class);
        if (uc == null || uc == 0) {
            jdbc.update("INSERT INTO users(user_id,username,password,role,display_name,email,enabled)" +
                        "VALUES(?,?,?,?,?,?,1)",
                        "usr_admin","admin","{noop}admin123","ADMIN","관리자","admin@portal.com");
            jdbc.update("INSERT INTO users(user_id,username,password,role,display_name,email,enabled)" +
                        "VALUES(?,?,?,?,?,?,1)",
                        "usr_user1","user1","{noop}user123","USER","홍길동","user1@portal.com");
            jdbc.update("INSERT INTO users(user_id,username,password,role,display_name,email,enabled)" +
                        "VALUES(?,?,?,?,?,?,1)",
                        "usr_user2","user2","{noop}user123","USER","이순신","user2@portal.com");
            log.info("[DB] users seeded");
        } else {
            // 기존 데이터 password prefix 보정
            jdbc.update("UPDATE users SET password='{noop}admin123'" +
                        " WHERE username='admin' AND password NOT LIKE '{%'");
            jdbc.update("UPDATE users SET password='{noop}user123'" +
                        " WHERE username IN('user1','user2') AND password NOT LIKE '{%'");
        }

        Integer ac = jdbc.queryForObject("SELECT COUNT(*) FROM apps", Integer.class);
        if (ac == null || ac == 0) {
            String sql = "INSERT INTO apps(app_id,app_name,app_url,app_icon,app_type,description,sort_order,enabled,roles)" +
                         "VALUES(?,?,?,?,?,?,?,1,?)";
            jdbc.update(sql,"app_home",   "홈",       "/home",           "home",       "iframe","홈 대시보드",   1,"ALL");
            jdbc.update(sql,"app_service","서비스",    "/service",        "settings",   "iframe","서비스 관리",   2,"ALL");
            jdbc.update(sql,"app_board",  "게시판",    "/board.jsp",      "list",       "jsp",  "공지사항 게시판",3,"ALL");
            jdbc.update(sql,"app_report", "리포트",    "/report.jsp",     "bar-chart",  "jsp",  "통계 리포트",   4,"ALL");
            jdbc.update(sql,"app_user",   "사용자관리", "/admin/users.jsp","users",      "jsp",  "사용자 관리",   5,"ADMIN");
            jdbc.update(sql,"app_mypage", "마이페이지", "/mypage.jsp",     "user",       "jsp",  "내 정보 관리",  6,"ALL");
            jdbc.update(sql,"app_help",   "도움말",    "/help.jsp",       "help-circle","jsp",  "사용자 매뉴얼", 7,"ALL");
            log.info("[DB] apps seeded");
        }
        log.info("[DB] seed done. users={}, apps={}",
            jdbc.queryForObject("SELECT COUNT(*) FROM users",Integer.class),
            jdbc.queryForObject("SELECT COUNT(*) FROM apps", Integer.class));
    }
}
