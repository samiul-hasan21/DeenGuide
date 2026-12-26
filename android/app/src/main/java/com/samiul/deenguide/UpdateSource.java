package com.samiul.deenguide;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Locale;
import java.util.regex.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

/** Only public release metadata and assets for this repository. No GitHub credentials. */
final class UpdateSource {
    static final String REPO="samiul-hasan21/DeenGuide";
    static final String API="https://api.github.com/repos/"+REPO+"/releases/latest";
    static final class Release {
        final String version, asset, notes, digest;
        final long code, size;
        Release(String v,long c,String name,String notes,long bytes,String digest) {
            version=v;code=c;asset=name;this.notes=notes;size=bytes;this.digest=digest;
        }
        String url(){return "https://github.com/"+REPO+"/releases/download/v"+version+"/"+asset;}
        JSONObject json() throws JSONException {
            return new JSONObject().put("version",version).put("code",code)
                .put("notes",notes).put("size",size);
        }
    }
    static Release parse(JSONObject release, String current, long installed, String channel) throws Exception {
        String tag=release.getString("tag_name");
        if (release.optBoolean("draft") || release.optBoolean("prerelease") || !tag.startsWith("v"))
            return null;
        String v=tag.substring(1);
        if (!UpdateFormat.valid(v)||UpdateFormat.compare(v,current)<=0) return null;
        String notes=release.optString("body","").trim();
        if (notes.length()>2400) notes=notes.substring(0,2400)+"…";
        JSONArray files=release.getJSONArray("assets");
        Pattern expected=Pattern.compile("DeenGuide-v"+Pattern.quote(v)+"-([1-9][0-9]{0,9})-"
            + Pattern.quote(channel)+(channel.equals("public")?"\\.apk":"\\.apk\\.enc"));
        for (int i=0;i<files.length();i++) {
            JSONObject file=files.getJSONObject(i);
            String name=file.optString("name");
            Matcher match=expected.matcher(name);
            if (!match.matches()||!"uploaded".equals(file.optString("state"))) continue;
            long code=Long.parseLong(match.group(1)), size=file.getLong("size");
            if (code<=installed||code>2100000000L||size<1||size>UpdateFormat.MAX_BYTES)
                throw new IOException("No installable build");
            String digest=file.isNull("digest")?"":file.optString("digest","");
            if (!digest.isEmpty() && !digest.matches("sha256:[0-9a-f]{64}")) throw new IOException("Bad digest");
            return new Release(v,code,name,notes,size,digest);
        }
        throw new IOException("No matching update channel");
    }

    static boolean allowed(URL url) {
        String h=url.getHost().toLowerCase(Locale.ROOT);
        return "https".equals(url.getProtocol()) && url.getUserInfo()==null &&
            (url.getPort()==-1||url.getPort()==443) &&
            (h.equals("github.com")||h.equals("release-assets.githubusercontent.com")||
             h.equals("objects.githubusercontent.com")||h.equals("github-releases.githubusercontent.com"));
    }
    private static HttpsURLConnection connect(String address,boolean metadata) throws IOException {
        URL url=new URL(address);
        for(int i=0;i<5;i++) {
            if(metadata?!url.toString().equals(API):!allowed(url))throw new IOException("Unexpected host");
            HttpsURLConnection conn=(HttpsURLConnection)url.openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(25000);
            conn.setUseCaches(false);
            conn.setRequestProperty("User-Agent","DeenGuide-Android-Updater");
            conn.setRequestProperty("Accept",metadata?"application/vnd.github+json":"application/octet-stream");
            conn.setRequestProperty("Accept-Encoding","identity");
            try {
                int status=conn.getResponseCode();
                if(status==200)return conn;
                if(!metadata && (status==301||status==302||status==303||status==307||status==308)){
                    String to=conn.getHeaderField("Location");
                    if(to==null)throw new IOException("Missing redirect");
                    url=new URL(url,to);
                    conn.disconnect();
                }else throw new IOException("HTTP "+status);
            }catch(IOException e){conn.disconnect();throw e;}
        }
        throw new IOException("Too many redirects");
    }

    static Release latest(String current,long code,byte[] key) throws Exception {
        HttpsURLConnection conn=connect(API,true);
        try(InputStream in=conn.getInputStream();ByteArrayOutputStream bytes=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];int n;
            while ((n=in.read(buf))!=-1) {
                if(bytes.size()+n>512*1024)throw new IOException("Oversize metadata");
                bytes.write(buf,0,n);
            }
            return parse(new JSONObject(new String(bytes.toByteArray(),StandardCharsets.UTF_8)),
                current,code,UpdateFormat.channel(key));
        }finally{conn.disconnect();}
    }

    interface Progress {void show(int percent) throws IOException;}
    static void download(Release r,File out,Progress progress) throws Exception {
        HttpsURLConnection conn=connect(r.url(),false);
        try(InputStream in=conn.getInputStream();OutputStream file=new FileOutputStream(out)){
            copy(r,in,file,progress);
        }finally{conn.disconnect();}
    }
    static void copy(Release r,InputStream in,OutputStream out,Progress progress) throws Exception {
        MessageDigest hash=MessageDigest.getInstance("SHA-256");
        byte[] buffer=new byte[65536];long count=0;int n,last=-1;
        while((n=in.read(buffer))!=-1){
            count+=n;
            if(count>r.size||count>UpdateFormat.MAX_BYTES)throw new IOException("Unexpected size");
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            int pct=(int)(100*count/r.size);
            if(last!=pct){progress.show(pct);last=pct;}
            hash.update(buffer,0,n);
            out.write(buffer,0,n);
        }
        if(count!=r.size)throw new EOFException();
        if(!r.digest.isEmpty()){
            StringBuilder actual=new StringBuilder("sha256:");
            for(byte b:hash.digest())actual.append(String.format(Locale.ROOT,"%02x",b&255));
            if(!actual.toString().equals(r.digest))throw new IOException("Digest mismatch");
        }
    }
}
