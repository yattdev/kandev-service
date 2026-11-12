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
    static { RequiredImageSubstitutor.configure(); }
    @Test
    void realMySqlNativeTagLifecycleAndRyukRemainEnabled() throws Exception {
        exercise("mysql:8.4.11");
    }
    @Test
    void realMySqlNativeDigestLifecycleAndRyukRemainEnabled() throws Exception {
        exercise("mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d");
    }
    private void exercise(String image) throws Exception {
        UntrackedSelectedFixture.verifySelection();
        assertEquals("21", System.getProperty("java.specification.version"));
        assertEquals("false", System.getenv("TESTCONTAINERS_RYUK_DISABLED"));
        try (var mysql = new MySQLContainer<>(DockerImageName.parse(image).asCompatibleSubstituteFor("mysql"))
                .withDatabaseName("fixture").withUsername("fixture").withPassword(java.util.UUID.randomUUID().toString())
                .withImagePullPolicy(PullPolicy.alwaysPull()).withStartupTimeout(Duration.ofMinutes(3))) {
            mysql.start();
            var docker = DockerClientFactory.instance().client();
            assertTrue(docker.listContainersCmd().exec().stream().anyMatch(c -> c.getImage().contains("testcontainers/ryuk")), "Ryuk must be running");
            assertEquals("sha256:ee241324a55f4651d8601d3dcd4a294c5d6c363c46263f7e8d542bbc9c0deacc", docker.inspectContainerCmd(mysql.getContainerId()).exec().getImageId());
            System.out.println("MYSQL_IMAGE_PASS " + image + " config=sha256:ee241324a55f4651d8601d3dcd4a294c5d6c363c46263f7e8d542bbc9c0deacc");
            var ryuk = docker.listContainersCmd().exec().stream().filter(c -> c.getImage().contains("testcontainers/ryuk:0.12.0")).findFirst().orElseThrow();
            assertEquals("sha256:a926383422af308b62b39b3c3527fb4af09cb99fcae506e07c6b6429b513792d", docker.inspectContainerCmd(ryuk.getId()).exec().getImageId());
            try (var connection = DriverManager.getConnection(mysql.getJdbcUrl(), mysql.getUsername(), mysql.getPassword());
                 var statement = connection.createStatement()) {
                try (var version = statement.executeQuery("SELECT VERSION()")) {
                    assertTrue(version.next()); assertTrue(version.getString(1).startsWith("8.4.11")); System.out.println("MYSQL_VERSION_PASS " + version.getString(1));
                }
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
