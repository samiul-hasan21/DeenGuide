import com.samiul.deenguide.UpdateFormat;
import java.io.*;
import java.nio.file.*;
import java.util.Base64;

// Invoked only for signed release builds. No signing keys or API credentials are read here.
public class ProtectUpdate {
    public static void main(String[] args) throws Exception {
        byte[] key=Base64.getDecoder().decode(System.getenv("DG_UPDATE_KEY").trim());
        String file=UpdateFormat.name(args[1],Long.parseLong(args[2]),UpdateFormat.channel(key));
        Path apk=Paths.get(args[0]);
        if (Files.size(apk)+28 > UpdateFormat.MAX_BYTES) throw new IOException("Update too large");
        try (InputStream input=Files.newInputStream(apk);
             OutputStream output=Files.newOutputStream(Paths.get(file),StandardOpenOption.CREATE_NEW)) {
            UpdateFormat.transform(true,file,key,input,output);
        }
        System.out.println(file);
    }
}
