package qa;

import java.util.HashMap;
import org.testcontainers.DockerClientFactory;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.utility.DockerImageName;

public class RyukOrphanChild {
    public static void main(String[] args) {
        RequiredImageSubstitutor.configure();
        var network = Network.newNetwork();
        var orphan = new GenericContainer<>(DockerImageName.parse("alpine:3.17"))
                .withNetwork(network).withCommand("sleep", "300");
        orphan.start();
        var labels = new HashMap<>(DockerClientFactory.DEFAULT_LABELS);
        labels.put(DockerClientFactory.TESTCONTAINERS_SESSION_ID_LABEL, DockerClientFactory.SESSION_ID);
        String volume = DockerClientFactory.instance().client().createVolumeCmd()
                .withName("synthetic-ryuk-orphan-" + DockerClientFactory.SESSION_ID)
                .withLabels(labels)
                .exec().getName();
        System.out.println("QA_ORPHAN " + orphan.getContainerId() + " " + network.getId() + " " + volume);
        System.out.flush();
        Runtime.getRuntime().halt(0); // Deliberately bypass Java cleanup hooks.
    }
}
