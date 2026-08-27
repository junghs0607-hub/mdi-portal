package com.portal.repository;

import com.portal.model.User;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.apache.ibatis.annotations.Insert;

import java.util.List;
import java.util.Optional;

@Mapper
public interface UserRepository {

    @Select("SELECT user_id, username, password, role, display_name, email, enabled, created_at, updated_at " +
            "FROM users WHERE username = #{username} AND enabled = 1")
    Optional<User> findByUsername(@Param("username") String username);

    @Select("SELECT user_id, username, password, role, display_name, email, enabled, created_at, updated_at " +
            "FROM users WHERE user_id = #{userId} AND enabled = 1")
    Optional<User> findByUserId(@Param("userId") String userId);

    /** 활성/비활성 무관 조회 (관리자 페이지용) */
    @Select("SELECT user_id, username, password, role, display_name, email, enabled, created_at, updated_at " +
            "FROM users WHERE user_id = #{userId}")
    Optional<User> findAnyByUserId(@Param("userId") String userId);

    @Select("SELECT user_id, username, password, role, display_name, email, enabled, created_at, updated_at " +
            "FROM users ORDER BY username")
    List<User> findAll();

    @Insert("INSERT INTO users (user_id, username, password, role, display_name, email, enabled) " +
            "VALUES (#{userId}, #{username}, #{password}, #{role}, #{displayName}, #{email}, #{enabled})")
    void insert(User user);

    @Update("UPDATE users SET display_name = #{displayName}, email = #{email}, " +
            "updated_at = datetime('now','localtime') WHERE user_id = #{userId}")
    void updateProfile(User user);

    @Update("UPDATE users SET role = #{role}, enabled = #{enabled}, display_name = #{displayName}, " +
            "email = #{email}, updated_at = datetime('now','localtime') WHERE user_id = #{userId}")
    void updateAccount(User user);
}
