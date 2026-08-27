package com.portal.config;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

import javax.sql.DataSource;
import java.io.File;

@Configuration
public class DataSourceConfig {

    @Value("${portal.db.path}")
    private String dbPath;

    @Bean
    @Primary
    public DataSource dataSource() {
        File dbFile = new File(dbPath);
        File dbDir  = dbFile.getParentFile();
        if (dbDir != null && !dbDir.exists()) {
            dbDir.mkdirs();
        }

        HikariConfig cfg = new HikariConfig();
        cfg.setDriverClassName("org.sqlite.JDBC");
        cfg.setJdbcUrl("jdbc:sqlite:" + dbPath +
                "?journal_mode=WAL" +
                "&synchronous=NORMAL" +
                "&busy_timeout=30000" +
                "&foreign_keys=true");
        cfg.setMaximumPoolSize(1);
        cfg.setMinimumIdle(1);
        cfg.setConnectionTimeout(30000);
        cfg.setIdleTimeout(600000);
        cfg.setMaxLifetime(1800000);
        cfg.setConnectionTestQuery("SELECT 1");
        cfg.setPoolName("SQLitePool");

        return new HikariDataSource(cfg);
    }
}
