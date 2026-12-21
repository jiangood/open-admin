package io.github.jiangood.openadmin.framework.config.security;

import cn.hutool.core.collection.CollUtil;
import io.github.jiangood.openadmin.framework.auth.AuthErrorCode;
import io.github.jiangood.openadmin.framework.config.GeneratedValueStore;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.util.ArrayTool;
import io.github.jiangood.openadmin.util.ResponseTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.web.server.servlet.CookieSameSiteSupplier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.annotation.web.configurers.HeadersConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;
import org.springframework.security.web.authentication.session.CompositeSessionAuthenticationStrategy;
import org.springframework.security.web.authentication.session.RegisterSessionAuthenticationStrategy;
import org.springframework.security.web.session.ConcurrentSessionFilter;
import org.springframework.security.web.session.HttpSessionEventPublisher;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import java.security.SecureRandom;
import java.util.Base64;
import java.util.List;
import java.util.Locale;

@Slf4j
@Configuration
@RequiredArgsConstructor
@EnableWebSecurity
@EnableMethodSecurity  // 必须启用这个注解
public class SecurityConfig {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private final SystemProperties systemProperties;
    private final Environment environment;

    private final SecurityHolder securityHolder;

    @Bean
    @Order(1)
    public SecurityFilterChain securityFilterChain(HttpSecurity http,
                                                   SessionRegistry sessionRegistry,
                                                   GeneratedValueStore generatedValueStore) throws Exception {
        http.securityMatcher("/api/**", "/ureport/**")
                .cors(Customizer.withDefaults())
                .headers(cfg -> cfg
                        .frameOptions(HeadersConfigurer.FrameOptionsConfig::sameOrigin)
                        .contentSecurityPolicy(csp -> csp.policyDirectives(
                                "default-src 'self'; " +
                                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; " +
                                "style-src 'self' 'unsafe-inline'; " +
                                "img-src 'self' data: blob:; " +
                                "font-src 'self' data:; " +
                                "connect-src 'self' ws:"
                        ))
                )
                .csrf(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .addFilterBefore(new CsrfOriginFilter(systemProperties), UsernamePasswordAuthenticationFilter.class)
                .authorizeHttpRequests(authz -> {
                    authz.requestMatchers("/api/public/**", "/api/auth/**", "/api/avatars/**", "/api/tinymce/**").permitAll()
                            .requestMatchers("/api/file/public/**").permitAll()
                            .requestMatchers("/api/file/**").authenticated()
                            .requestMatchers("/api/**", "/ureport/**").authenticated();
                    if (CollUtil.isNotEmpty(systemProperties.getLoginExcludePathPatterns())) {
                        authz.requestMatchers(ArrayTool.toStrArr(systemProperties.getLoginExcludePathPatterns())).permitAll();
                    }
                })
                .sessionManagement(cfg -> {
                    log.info("会话 cookie: name={} path={} timeout={}",
                            environment.getProperty("server.servlet.session.cookie.name", "JSESSIONID"),
                            environment.getProperty("server.servlet.session.cookie.path",
                                    environment.getProperty("server.servlet.context-path", "/")),
                            environment.getProperty("server.servlet.session.timeout", "180m"));

                    cfg.sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED);
                    cfg.sessionAuthenticationStrategy(new CompositeSessionAuthenticationStrategy(List.of(
                            new ChangeSessionIdAuthenticationStrategy(),
                            new RegisterSessionAuthenticationStrategy(sessionRegistry))));
                })
                .addFilter(new ConcurrentSessionFilter(
                        sessionRegistry,
                        new ConcurrentSessionExpiredStrategy(systemProperties)));

        String rememberMeKey = generatedValueStore.getOrCreate(
                "sys.remember-me-key",
                SecurityConfig::generateRememberMeKey);
        http.rememberMe(cfg -> cfg
                .key(rememberMeKey)
                .tokenValiditySeconds(systemProperties.getRememberMeDays() * 24 * 60 * 60)
                .rememberMeParameter("rememberMe")
                .rememberMeCookieName(rememberMeCookieName()));
        log.info("已启用记住我，有效期 {} 天", systemProperties.getRememberMeDays());

        http.exceptionHandling(cfg -> {
            cfg.accessDeniedHandler((request, response, e) -> ResponseTool.response(response, AjaxResult.FORBIDDEN))
                    .authenticationEntryPoint((request, response, e) -> {
                        response.setStatus(HttpStatus.UNAUTHORIZED.value());
                        ResponseTool.response(response, AuthErrorCode.UNAUTHORIZED.result());
                    });
        });

        DefaultSecurityFilterChain chain = http.build();

        securityHolder.setSharedObjects(http.getSharedObjects());

        return chain;
    }

    @Bean
    @Order(3)
    public SecurityFilterChain defaultFilterChain(HttpSecurity http) throws Exception {
        // 静态资源由 WebMvc 的缓存策略控制；默认的 no-cache 头会让带哈希的 assets 无法命中缓存
        http.cors(Customizer.withDefaults())
                .headers(cfg -> cfg.cacheControl(HeadersConfigurer.CacheControlConfig::disable))
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().permitAll()
                );
        return http.build();
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration configuration = new CorsConfiguration();
        List<String> origins = systemProperties.getAllowedOrigins();
        if (CollUtil.isNotEmpty(origins)) {
            List<String> normalized = origins.stream()
                    .filter(origin -> origin != null && !origin.isBlank())
                    .map(origin -> origin.trim().replaceAll("/+$", ""))
                    .toList();
            if (normalized.contains("*")) {
                throw new IllegalStateException("sys.allowed-origins 不允许配置 *（跨源请求需携带凭证）");
            }
            configuration.setAllowedOrigins(normalized);
            configuration.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"));
            configuration.setAllowedHeaders(List.of("*"));
            configuration.setExposedHeaders(List.of("Content-Disposition", "Content-Range", "Accept-Ranges", "Content-Length"));
            configuration.setAllowCredentials(true);
            configuration.setMaxAge(3600L);
        }
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", configuration);
        return source;
    }

    @Bean
    public CookieSameSiteSupplier rememberMeCookieSameSiteSupplier() {
        String sameSite = environment.getProperty("server.servlet.session.cookie.same-site", "lax")
                .trim().toLowerCase(Locale.ROOT);
        CookieSameSiteSupplier supplier = switch (sameSite) {
            case "none" -> CookieSameSiteSupplier.ofNone();
            case "strict" -> CookieSameSiteSupplier.ofStrict();
            default -> CookieSameSiteSupplier.ofLax();
        };
        return supplier.whenHasName(rememberMeCookieName());
    }

    private String rememberMeCookieName() {
        return environment.getProperty("server.servlet.session.cookie.name", "JSESSIONID") + "-REMEMBER";
    }

    private static String generateRememberMeKey() {
        byte[] bytes = new byte[32];
        SECURE_RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    @Bean
    public SessionRegistry sessionRegistry() {
        return new SessionRegistryImpl();
    }

    @Bean
    public HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }
}
