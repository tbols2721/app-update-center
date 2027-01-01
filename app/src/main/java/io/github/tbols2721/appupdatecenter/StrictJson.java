package io.github.tbols2721.appupdatecenter;

import java.util.*;
import java.nio.*;
import java.nio.charset.*;

/** Bounded, duplicate-key rejecting parser for the small public release documents. */
final class StrictJson {
    private final String s; private int at, nodes;
    private StrictJson(byte[] bytes) throws Exception {
        if (bytes.length > 262144) throw bad();
        s=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();
    }
    static Object parse(byte[] b) throws Exception {
        StrictJson p=new StrictJson(b); Object result=p.value(0); p.ws(); if(p.at!=p.s.length()) throw bad(); return result;
    }
    private static IllegalArgumentException bad(){return new IllegalArgumentException("Invalid release JSON");}
    private void ws(){while(at<s.length()&&" \r\n\t".indexOf(s.charAt(at))>=0)at++;}
    private boolean take(char c){ws();if(at<s.length()&&s.charAt(at)==c){at++;return true;}return false;}
    private void need(char c){if(!take(c))throw bad();}
    private Object value(int depth){
        ws();if(depth>16||++nodes>12000||at>=s.length())throw bad(); char c=s.charAt(at);
        if(c=='{'){at++;Map<String,Object> m=new LinkedHashMap<>();if(take('}'))return m;do{String k=string();need(':');if(m.containsKey(k)||m.size()>=2048)throw bad();m.put(k,value(depth+1));}while(take(','));need('}');return m;}
        if(c=='['){at++;List<Object> a=new ArrayList<>();if(take(']'))return a;do{if(a.size()>=2048)throw bad();a.add(value(depth+1));}while(take(','));need(']');return a;}
        if(c=='"')return string();
        for(String literal:new String[]{"true","false","null"})if(s.startsWith(literal,at)){at+=literal.length();return literal.equals("null")?null:Boolean.valueOf(literal);}
        int start=at;if(c=='-')at++;if(at>=s.length())throw bad();
        if(s.charAt(at)=='0'){at++;}else {if(s.charAt(at)<'1'||s.charAt(at)>'9')throw bad();while(at<s.length()&&asciiDigit(s.charAt(at)))at++;}
        // GitHub release/asset metadata uses integer JSON numbers. Reject fractional/exponent notation.
        try{return Long.valueOf(s.substring(start,at));}catch(NumberFormatException e){throw bad();}
    }
    private static boolean asciiDigit(char c){return c>='0'&&c<='9';}
    private String string(){ws();if(at>=s.length()||s.charAt(at++)!='"')throw bad();StringBuilder b=new StringBuilder();
        while(at<s.length()){
            char c=s.charAt(at++);if(c=='"') { for(int i=0;i<b.length();i++){char ch=b.charAt(i);if(Character.isHighSurrogate(ch)){if(++i>=b.length()||!Character.isLowSurrogate(b.charAt(i)))throw bad();}else if(Character.isLowSurrogate(ch))throw bad();}return b.toString(); }
            if(c<32)throw bad();if(c=='\\'){
                if(at>=s.length())throw bad();char e=s.charAt(at++);switch(e){case '"':case '\\':case '/':c=e;break;case 'b':c='\b';break;case 'f':c='\f';break;case 'n':c='\n';break;case 'r':c='\r';break;case 't':c='\t';break;case 'u':if(at+4>s.length())throw bad();int n=0;for(int j=0;j<4;j++){char h=s.charAt(at++);int x=Character.digit(h,16);if(x<0||h>127)throw bad();n=n*16+x;}c=(char)n;break;default:throw bad();}
            } b.append(c);if(b.length()>65536)throw bad();
        }throw bad();
    }
}
