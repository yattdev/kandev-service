package qa;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.ImageNameSubstitutor;
import org.testcontainers.utility.TestcontainersConfiguration;
public final class RequiredImageSubstitutor extends ImageNameSubstitutor {
    public static void configure() {
        TestcontainersConfiguration.getInstance().getUserProperties().setProperty("image.substitutor", RequiredImageSubstitutor.class.getName());
    }
    @Override public DockerImageName apply(DockerImageName original) {
        if (original.asCanonicalNameString().equals("testcontainers/ryuk:0.11.0")) {
            return DockerImageName.parse("testcontainers/ryuk:0.12.0").asCompatibleSubstituteFor(original);
        }
        return original;
    }
    @Override protected String getDescription() { return "Public QA exact required Ryuk 0.12.0 fixture"; }
}
