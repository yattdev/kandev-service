package qa;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.testcontainers.DockerClientFactory;
import static org.junit.jupiter.api.Assertions.*;

class RyukCrashCleanupTest {
    static { RequiredImageSubstitutor.configure(); }
    @Test
    void ryukRemovesExactOrphansAfterJvmAbruptExit() throws Exception {
        assertEquals("false", System.getenv("TESTCONTAINERS_RYUK_DISABLED"));
        String classpath = System.getProperty("surefire.test.class.path");
        assertNotNull(classpath);
        Path log = Files.createTempFile("synthetic-ryuk-orphan-", ".log");
        Process child = new ProcessBuilder("java", "-cp", classpath, "qa.RyukOrphanChild")
                .redirectErrorStream(true).redirectOutput(log.toFile()).start();
        try {
            assertTrue(child.waitFor(120, TimeUnit.SECONDS), "Synthetic child startup must finish");
            assertEquals(0, child.exitValue(), Files.readString(log));
            String[] ids = Files.readAllLines(log).stream().filter(line -> line.startsWith("QA_ORPHAN "))
                    .findFirst().orElseThrow().split(" ");
            var docker = DockerClientFactory.instance().client();
            boolean cleaned = false;
            for (int attempt = 0; attempt < 120; attempt++) {
                boolean container = docker.listContainersCmd().withShowAll(true).exec().stream().anyMatch(c -> c.getId().equals(ids[1]));
                boolean network = docker.listNetworksCmd().exec().stream().anyMatch(n -> n.getId().equals(ids[2]));
                boolean volume = Optional.ofNullable(docker.listVolumesCmd().exec().getVolumes()).orElse(List.of()).stream().anyMatch(v -> v.getName().equals(ids[3]));
                if (!container && !network && !volume) { cleaned = true; break; }
                Thread.sleep(500);
            }
            assertTrue(cleaned, "Ryuk must remove this exact crashed session's container, network and volume");
            System.out.println("RYUK_CRASH_CLEANUP_PASS exact_container_network_volume");
        } finally {
            if (child.isAlive()) child.destroyForcibly().waitFor();
            Files.deleteIfExists(log);
        }
    }
}
