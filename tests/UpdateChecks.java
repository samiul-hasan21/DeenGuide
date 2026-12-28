package com.samiul.deenguide;

import java.io.*;
import java.net.URL;
import java.security.*;
import java.util.*;
import org.json.*;

public final class UpdateChecks {
    interface Operation { void run() throws Exception; }
    static void rejects(Operation op) throws Exception {
        try { op.run(); } catch (IOException | GeneralSecurityException expected) { return; }
        throw new AssertionError("Expected an invalid update to fail");
    }

    static byte[] process(boolean encrypt,String name,byte[] key,byte[] data) throws Exception {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        UpdateFormat.transform(encrypt,name,key,new ByteArrayInputStream(data),out);
        return out.toByteArray();
    }

    // Simulate a configured phone that missed the public launch and a phone already migrated.
    static void migration(byte[] key, byte[] apk) throws Exception {
        String channel=UpdateFormat.channel(key);
        String wrapped=UpdateFormat.name("4.2",190,channel);
        String direct=UpdateFormat.name("4.2",190,"public");
        byte[] encrypted=process(true,wrapped,key,apk);
        JSONObject legacyFile=new JSONObject().put("name",wrapped).put("state","uploaded").put("size",encrypted.length);
        JSONObject publicFile=new JSONObject().put("name",direct).put("state","uploaded").put("size",apk.length);
        JSONObject release=new JSONObject().put("tag_name","v4.2");
        for (boolean publicFirst : List.of(true,false)) {
            release.put("assets",new JSONArray().put(publicFirst?publicFile:legacyFile)
                .put(publicFirst?legacyFile:publicFile));
            UpdateSource.Release old=UpdateSource.parse(release,"3.1",111,channel);
            UpdateSource.Release migrated=UpdateSource.parse(release,"4.0",170,UpdateFormat.channel(null));
            assert old.asset.equals(wrapped) && migrated.asset.equals(direct);
            assert old.code==migrated.code && old.version.equals(migrated.version);
            assert Arrays.equals(apk,process(false,old.asset,key,encrypted));
            assert UpdateSource.parse(release,"4.2",190,"public")==null;
            rejects(()->UpdateSource.parse(release,"3.1",111,"unknown"));
        }
    }

    public static void main(String[] args) throws Exception {
        if (!UpdateChecks.class.desiredAssertionStatus()) throw new AssertionError("Use -ea");
        assert UpdateFormat.compare("3.10","3.9.1")>0;
        assert UpdateFormat.compare("3.1.0","3.1")==0;
        assert !UpdateFormat.valid("3.2-beta") && !UpdateFormat.valid("../3.2");
        byte[] key=new byte[32], data=new byte[203013];
        SecureRandom random=new SecureRandom();
        random.nextBytes(key);
        random.nextBytes(data);
        migration(key,data);
        String channel=UpdateFormat.channel(key), name=UpdateFormat.name("3.10",145,channel);
        byte[] encoded=process(true,name,key,data);
        assert Arrays.equals(data,process(false,name,key,encoded));
        rejects(()->process(false,"other",key,encoded));
        rejects(()->process(false,name,new byte[32],encoded));
        rejects(()->process(false,name,key,new byte[7]));
        String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(encoded));
        JSONObject file=new JSONObject().put("name",name).put("state","uploaded")
            .put("digest","sha256:"+hash).put("size",encoded.length);
        JSONObject metadata=new JSONObject().put("tag_name","v3.10").put("body","What's new")
            .put("assets",new JSONArray().put(file));
        UpdateSource.Release r=UpdateSource.parse(metadata,"3.9",144,channel);
        assert r.code==145 && r.asset.equals(name) && r.notes.equals("What's new");
        assert UpdateSource.allowed(new URL(r.url()));
        for(String bad : List.of("http://github.com","https://github.com.invalid","https://example.org@github.com","https://github.com:444"))
            assert !UpdateSource.allowed(new URL(bad));
        assert UpdateSource.parse(metadata,"3.10",144,channel)==null;
        for(String flag : List.of("draft","prerelease")) {
            assert UpdateSource.parse(metadata.put(flag,true),"3.9",144,channel)==null;
            metadata.put(flag,false);
        }
        rejects(()->UpdateSource.parse(metadata,"3.9",145,channel));
        rejects(()->UpdateSource.parse(metadata,"3.9",144,"public"));
        file.put("size",UpdateFormat.MAX_BYTES+1);
        rejects(()->UpdateSource.parse(metadata,"3.9",144,channel));
        file.put("size",encoded.length).put("name",UpdateFormat.name("3.10",145,"public"));
        assert UpdateSource.parse(metadata,"3.9",144,"public").asset.endsWith("-public.apk");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        List<Integer> progress=new ArrayList<>();
        UpdateSource.copy(r,new ByteArrayInputStream(encoded),out,progress::add);
        assert progress.size()>1 && progress.get(progress.size()-1)==100 && Arrays.equals(out.toByteArray(),encoded);
        rejects(()->UpdateSource.copy(r,new ByteArrayInputStream(data),out,p->{}));
        rejects(()->UpdateSource.copy(r,new ByteArrayInputStream(encoded),out,p->{throw new InterruptedIOException();}));
        encoded[30]^=1;
        rejects(()->UpdateSource.copy(r,new ByteArrayInputStream(encoded),out,p->{}));
        rejects(()->process(false,name,key,encoded));
        System.out.println("Migration, version, channel, release, URL, size, digest, cancellation and encryption tests passed.");
    }
}
