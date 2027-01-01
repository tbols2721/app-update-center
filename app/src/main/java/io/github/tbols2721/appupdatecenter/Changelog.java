package io.github.tbols2721.appupdatecenter;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Local bundled release history. No links, HTML, external files or release requests. */
final class Changelog {
    static final int MAX_BYTES=32768;
    private static final Pattern HEADING=Pattern.compile("## ((?:0|[1-9][0-9]{0,8})\\.(?:0|[1-9][0-9]{0,8})\\.(?:0|[1-9][0-9]{0,8})) \\(([1-9][0-9]{0,9})\\)");
    private static final Pattern NOTE=Pattern.compile("- [A-Za-z0-9][A-Za-z0-9 .,;:!?()'-]{0,296}[A-Za-z0-9.!?)]");
    private static final Pattern LINK_TOKEN=Pattern.compile("(?i)(?:https?:|www\\.)");
    record Entry(String version,long code,String notes){}
    static String read(InputStream input) throws IOException {
        try(input) {
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            byte[] buffer=new byte[4096];
            int n;
            while((n=input.read(buffer))!=-1) {
                if(n>MAX_BYTES-out.size())throw new IOException("Release history too large");
                out.write(buffer,0,n);
            }
            String result=out.toString(StandardCharsets.UTF_8);
            parse(result);
            return result;
        }
    }
    static java.util.List<Entry> parse(String text) throws IOException {
        if(text==null||text.length()>MAX_BYTES||!text.startsWith("# Changelog\n\n")||!text.endsWith("\n"))
            throw new IOException("Invalid release history");
        // This deliberately accepts plain, printable ASCII only. Do not run a
        // Markdown/HTML renderer or create links for release text.
        for(int i=0;i<text.length();i++){
            char c=text.charAt(i);
            if(c!='\n'&&(c<32||c>126))throw new IOException("Invalid release history character");
        }
        String[] lines=text.split("\n",-1);
        java.util.List<Entry> entries=new java.util.ArrayList<>();
        String version=null;
        long code=0,previousCode=2100000001L;
        String previousVersion=null;
        StringBuilder notes=new StringBuilder();
        for(int i=2;i<lines.length;i++){
            String line=lines[i];
            if(line.isEmpty()){
                if(version==null||notes.length()==0||i+1<lines.length&&!lines[i+1].startsWith("## "))
                    throw new IOException("Invalid release history separator");
                entries.add(new Entry(version,code,notes.toString()));
                version=null;notes.setLength(0);
                continue;
            }
            Matcher matcher=HEADING.matcher(line);
            if(matcher.matches()){
                if(version!=null||entries.size()>=100)throw new IOException("Invalid release history section");
                version=matcher.group(1);code=Long.parseLong(matcher.group(2));
                if(code>=previousCode||previousVersion!=null&&!lowerVersion(version,previousVersion))
                    throw new IOException("Invalid release history order");
                previousCode=code;previousVersion=version;
            }else{
                if(version==null||!NOTE.matcher(line).matches()||LINK_TOKEN.matcher(line).find()||notes.length()+line.length()+(notes.length()>0?1:0)>4095)
                    throw new IOException("Invalid release history note");
                if(notes.length()>0)notes.append('\n');
                notes.append(line);
            }
        }
        if(version!=null||entries.isEmpty())throw new IOException("Incomplete release history");
        return java.util.List.copyOf(entries);
    }
    private static boolean lowerVersion(String candidate,String previous){
        String[] a=candidate.split("\\."),b=previous.split("\\.");
        for(int i=0;i<3;i++){int x=Integer.parseInt(a[i]),y=Integer.parseInt(b[i]);if(x!=y)return x<y;}
        return false;
    }
    static String display(String content,String installedVersion,long installedCode) throws IOException {
        java.util.List<Entry> history=parse(content);
        Entry current=history.get(0);
        if(!current.version().equals(installedVersion)||current.code()!=installedCode)throw new IOException("Version mismatch");
        StringBuilder result=new StringBuilder("Installed version "+installedVersion+" ("+installedCode+")");
        for(int i=0;i<history.size();i++){
            Entry e=history.get(i);
            result.append("\n\n").append(i==0?"This version":"Version "+e.version()+" ("+e.code()+")").append('\n');
            result.append(e.notes());
        }
        return result.toString();
    }
    private Changelog(){}
}
