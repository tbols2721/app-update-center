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
        require(entries.size()==2&&entries.get(0).version().equals("0.1.1")&&entries.get(0).code()==2);
        require(entries.get(1).version().equals("0.1.0")&&entries.get(1).code()==1);
        String text=Changelog.display(history,"0.1.1",2);
        require(text.startsWith("Installed version 0.1.1 (2)"));
        require(text.contains(entries.get(0).notes())&&text.contains(entries.get(1).notes()));
        reject(()->Changelog.display(history,"0.1.0",2));
        reject(()->Changelog.display(history,"0.1.1",1));
        reject(()->Changelog.read(new ByteArrayInputStream(new byte[Changelog.MAX_BYTES+1])));
        for(String bad:new String[]{"",history+"\n",history.replace("(2)","(1)"),history.replace("0.1.1","0.1.0"),history.replace("- Added an","-  Added an"),history.replace("Added an","Added\r an"),history.replace("Added an","Added\t an"),history.replace("- Added an","# Added an"),history.substring(0,history.length()-1),history.replace("Added an","Added @person"),history.replace("Added an","Added WWW.example.com"),history.replace("Added an","Added HTTPS:example.com"),history.replace("Added an","Added <img>"),history.replace("Added an","Added **text**"),history.replace("Added an","Added \u202Etext")})
            reject(()->Changelog.parse(bad));
        reject(()->Changelog.read(new ByteArrayInputStream(new byte[]{(byte)0xc0,(byte)0xaf})));
        System.out.println("Offline history parser, current version and bounds verified");
    }
}
