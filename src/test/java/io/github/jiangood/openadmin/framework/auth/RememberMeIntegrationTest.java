package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.modules.system.entity.SysUser;
import io.github.jiangood.openadmin.modules.system.repository.SysUserRepository;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.security.crypto.password.PasswordEncoder;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                // CI 等环境不一定能写 /data；同时避免测试依赖会话落盘目录
                "sys.data-dir=target/test-data",
                "server.servlet.session.persistent=false"
        })
class RememberMeIntegrationTest {
    private static final String PASSWORD = "Admin@123456";
    private static final String REMEMBER_COOKIE = "JSESSIONID-REMEMBER";

    private final HttpClient http = HttpClient.newHttpClient();

    @LocalServerPort
    private int port;

    @Autowired
    private SysUserRepository userRepository;

    @Autowired
    private PasswordEncoder passwordEncoder;

    @Autowired
    private SystemProperties systemProperties;

    private String account;

    @BeforeEach
    void setUp() {
        account = "remember-test-" + UUID.randomUUID().toString().substring(0, 8);
        SysUser user = new SysUser();
        user.setAccount(account);
        user.setName("Remember Test");
        user.setEnabled(true);
        user.setPassword(passwordEncoder.encode(PASSWORD));
        userRepository.save(user);
    }

    @AfterEach
    void tearDown() {
        userRepository.findByAccount(account).ifPresent(userRepository::delete);
    }

    @Test
    void loginShouldIssueRememberMeCookieAndLogoutShouldClearIt() throws Exception {
        String body = "{\"username\":\"" + account + "\",\"password\":\"" + encodePassword(PASSWORD) + "\"}";
        HttpResponse<String> login = send(HttpRequest.newBuilder(uri("/admin/auth/login?rememberMe=true"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)));

        assertEquals(200, login.statusCode());
        assertTrue(login.body().contains("\"success\":true"));

        String rememberCookie = findCookie(login, REMEMBER_COOKIE);
        assertNotNull(rememberCookie, "登录成功后应下发 remember-me cookie");
        assertTrue(rememberCookie.contains("Max-Age=604800"));
        assertTrue(rememberCookie.contains("HttpOnly"));

        HttpResponse<String> autoLogin = send(HttpRequest.newBuilder(uri("/admin/my-orgs"))
                .header("Cookie", cookiePair(rememberCookie))
                .GET());

        assertEquals(200, autoLogin.statusCode());
        assertTrue(autoLogin.body().contains("\"success\":true"));

        String sessionCookie = findCookie(autoLogin, "JSESSIONID");
        assertNotNull(sessionCookie, "remember-me 自动登录后应创建新会话");

        HttpResponse<String> logout = send(HttpRequest.newBuilder(uri("/admin/auth/logout"))
                .header("Cookie", cookiePair(sessionCookie))
                .POST(HttpRequest.BodyPublishers.noBody()));

        assertEquals(200, logout.statusCode());
        String cleared = findCookie(logout, REMEMBER_COOKIE);
        assertNotNull(cleared, "退出登录应清除 remember-me cookie");
        assertTrue(cleared.contains("Max-Age=0") || cleared.contains("01 Jan 1970"));
    }

    @Test
    void siteInfoShouldExposeRememberMeDays() throws Exception {
        HttpResponse<String> res = send(HttpRequest.newBuilder(uri("/admin/public/site-info")).GET());

        assertEquals(200, res.statusCode());
        assertTrue(res.body().contains("\"rememberMeDays\":" + systemProperties.getRememberMeDays()));
    }

    private HttpResponse<String> send(HttpRequest.Builder builder) throws Exception {
        return http.send(builder.build(), HttpResponse.BodyHandlers.ofString());
    }

    private URI uri(String path) {
        return URI.create("http://localhost:" + port + path);
    }

    private String findCookie(HttpResponse<?> response, String name) {
        return response.headers().allValues("set-cookie").stream()
                .filter(cookie -> cookie.startsWith(name + "="))
                .findFirst()
                .orElse(null);
    }

    private String cookiePair(String setCookie) {
        return setCookie.split(";", 2)[0];
    }

    private String encodePassword(String plain) {
        byte[] source = plain.getBytes(StandardCharsets.UTF_8);
        byte[] encoded = new byte[source.length];
        for (int i = 0; i < source.length; i++) {
            encoded[i] = (byte) (source[i] + i + 2);
        }
        return Base64.getEncoder().encodeToString(encoded);
    }
}
