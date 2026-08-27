package com.portal.repository;

import com.portal.model.App;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

@Mapper
public interface AppRepository {

    @Select("SELECT app_id, app_name, app_url, app_icon, app_type, description, sort_order, enabled, roles " +
            "FROM apps WHERE enabled = 1 ORDER BY sort_order ASC")
    List<App> findAllEnabled();

    @Select("SELECT app_id, app_name, app_url, app_icon, app_type, description, sort_order, enabled, roles " +
            "FROM apps WHERE enabled = 1 " +
            // 콤마 구분 목록에서 정확히 해당 역할만 매칭 ('SUPERUSER' 같은 부분 오탐 방지)
            "AND (roles = 'ALL' OR instr(',' || replace(roles, ' ', '') || ',', ',' || #{role} || ',') > 0) " +
            "ORDER BY sort_order ASC")
    List<App> findByRole(@Param("role") String role);

    @Select("SELECT app_id, app_name, app_url, app_icon, app_type, description, sort_order, enabled, roles " +
            "FROM apps WHERE app_id = #{appId}")
    App findById(@Param("appId") String appId);
}
