package qa;
import org.junit.jupiter.api.Assertions;
public final class UntrackedSelectedFixture {
    public static void verifySelection() {
        Assertions.assertFalse(java.nio.file.Files.exists(java.nio.file.Path.of("omitted-large-synthetic-fixture.bin")));
        Assertions.assertTrue(java.nio.file.Files.isRegularFile(java.nio.file.Path.of("src/test/java/qa/UntrackedSelectedFixture.java")));
        System.out.println("SELECTED_SOURCE_PASS omitted_large_absent untracked_fixture_present");
    }
}
