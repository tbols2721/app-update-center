package io.github.tbols2721.appupdatecenter;

import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class ChangelogTest {
    private static void require(boolean ok){if(!ok)throw new AssertionError("Changelog assertion failed");}
    interface IO {void call()throws IOException;}
    private static void reject(IO f){try{f.call();throw new AssertionError("Bad history accepted");}catch(IOException expected){}}
    public static void main(String[] args)throws Exception{
        byte[] data=Files.readAllBytes(Path.of("CHANGELOG.md"));
        String history=Changelog.read(new ByteArrayInputStream(data));
        require(java.util.Arrays.equals(data,Files.readAllBytes(Path.of("app/src/main/assets/CHANGELOG.md"))));
        var entries=Changelog.parse(history);
        String gradle=Files.readString(Path.of("app/build.gradle"));
        var v=java.util.regex.Pattern.compile("(?m)^\\s*versionName '([^']+)'$").matcher(gradle);
        var c=java.util.regex.Pattern.compile("(?m)^\\s*versionCode ([0-9]+)$").matcher(gradle);
        require(v.find()&&c.find());
        String version=v.group(1);long code=Long.parseLong(c.group(1));
        require(entries.size()>=2&&entries.get(0).version().equals(version)&&entries.get(0).code()==code);
        var oldest=entries.get(entries.size()-1);
        require(oldest.version().equals("0.1.0")&&oldest.code()==1);
        require(oldest.notes().contains("Initial Android release for checking and updating five explicitly supported apps."));
        String text=Changelog.display(history,version,code);
        require(text.startsWith("Installed version "+version+" ("+code+")"));
        for(var entry:entries)require(text.contains(entry.notes()));
        reject(()->Changelog.display(history,"0.0.0",code));
        reject(()->Changelog.display(history,version,0));
        reject(()->Changelog.read(new ByteArrayInputStream(new byte[Changelog.MAX_BYTES+1])));
        for(String bad:new String[]{"",history+"\n",history.replace("(2)","(1)"),history.replace("0.1.1","0.1.0"),history.replace("- Added an","-  Added an"),history.replace("Added an","Added\r an"),history.replace("Added an","Added\t an"),history.replace("- Added an","# Added an"),history.substring(0,history.length()-1),history.replace("Added an","Added @person"),history.replace("Added an","Added WWW.example.com"),history.replace("Added an","Added HTTPS:example.com"),history.replace("Added an","Added <img>"),history.replace("Added an","Added **text**"),history.replace("Added an","Added \u202Etext")})
            reject(()->Changelog.parse(bad));
        reject(()->Changelog.read(new ByteArrayInputStream(new byte[]{(byte)0xc0,(byte)0xaf})));
        System.out.println("Offline history parser, current version and bounds verified");
    }
}
