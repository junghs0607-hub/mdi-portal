package com.portal.repository;

import com.portal.model.Personalization;
import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Optional;

@Mapper
public interface PersonalizationRepository {

    @Select("SELECT user_id, config, updated_at FROM user_mdi_personalization WHERE user_id = #{userId}")
    Optional<Personalization> findByUserId(@Param("userId") String userId);

    @Insert("INSERT OR REPLACE INTO user_mdi_personalization (user_id, config, updated_at) " +
            "VALUES (#{userId}, #{config}, datetime('now','localtime'))")
    void upsert(Personalization personalization);

    @Delete("DELETE FROM user_mdi_personalization WHERE user_id = #{userId}")
    void deleteByUserId(@Param("userId") String userId);
}
