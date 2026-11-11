package qa;

import java.sql.DriverManager;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.testcontainers.DockerClientFactory;
import org.testcontainers.containers.MySQLContainer;
import org.testcontainers.images.PullPolicy;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

class MySQLLifecycleTest {
    @Test
    void realMySqlLifecycleAndRyukRemainEnabled() throws Exception {
        assertEquals("false", System.getenv("TESTCONTAINERS_RYUK_DISABLED"));
        try (var mysql = new MySQLContainer<>(DockerImageName.parse("mysql:8.0.41"))
                .withDatabaseName("fixture").withUsername("fixture").withPassword(java.util.UUID.randomUUID().toString())
                .withImagePullPolicy(PullPolicy.alwaysPull()).withStartupTimeout(Duration.ofMinutes(3))) {
            mysql.start();
            var docker = DockerClientFactory.instance().client();
            assertTrue(docker.listContainersCmd().exec().stream().anyMatch(c -> c.getImage().contains("testcontainers/ryuk")), "Ryuk must be running");
            try (var connection = DriverManager.getConnection(mysql.getJdbcUrl(), mysql.getUsername(), mysql.getPassword());
                 var statement = connection.createStatement()) {
                statement.execute("CREATE TABLE fixture_values (id INT PRIMARY KEY, value_text VARCHAR(64) NOT NULL)");
                assertEquals(1, statement.executeUpdate("INSERT INTO fixture_values VALUES (1, 'real-mysql-value')"));
                try (var rows = statement.executeQuery("SELECT value_text FROM fixture_values WHERE id=1")) {
                    assertTrue(rows.next()); assertEquals("real-mysql-value", rows.getString(1)); assertFalse(rows.next());
                }
            }
            String identifier = mysql.getContainerId();
            mysql.stop();
            assertFalse(docker.listContainersCmd().withShowAll(true).exec().stream().anyMatch(c -> c.getId().equals(identifier)), "Explicit lifecycle cleanup must remove MySQL");
        }
    }
}
