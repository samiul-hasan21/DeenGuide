package com.samiul.deenguide;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import javax.crypto.*;
import javax.crypto.spec.*;

/** Shared by Android and the offline packaging tool. Uses a separate distribution secret. */
public final class UpdateFormat {
    public static final String PACKAGE = "com.samiul.deenguide.plus";
    public static final int MAX_BYTES = 64 * 1024 * 1024;
    private static final String NUMBER = "(0|[1-9][0-9]{0,8})";

    public static boolean valid(String v) {
        return v != null && v.matches(NUMBER + "\\." + NUMBER + "(\\." + NUMBER + ")?");
    }

    static int compare(String a, String b) {
        if (!valid(a) || !valid(b)) throw new IllegalArgumentException("Invalid version");
        String[] x=a.split("\\."), y=b.split("\\.");
        for (int i=0; i<3; i++) {
            int c=Integer.compare(i<x.length?Integer.parseInt(x[i]):0,i<y.length?Integer.parseInt(y[i]):0);
            if (c!=0) return c;
        }
        return 0;
    }

    public static String channel(byte[] key) throws GeneralSecurityException {
        if (key==null) return "public";
        if (key.length!=32) throw new InvalidKeyException("Expected a 32-byte update key");
        byte[] digest=MessageDigest.getInstance("SHA-256").digest(key);
        StringBuilder result=new StringBuilder();
        for (int i=0;i<10;i++) result.append(String.format(Locale.ROOT,"%02x",digest[i]&255));
        return result.toString();
    }

    public static String name(String v, long code, String channel) {
        if (!valid(v) || code<1 || code>2100000000L) throw new IllegalArgumentException("Invalid build");
        return "DeenGuide-v"+v+"-"+code+"-"+channel+".apk"+(channel.equals("public")?"":".enc");
    }

    // One random 96-bit nonce followed by AES-256-GCM ciphertext and its 128-bit tag.
    // Authenticate the asset name so version and build information cannot be relabeled.
    public static void transform(boolean seal, String asset, byte[] key, InputStream in, OutputStream out)
            throws IOException, GeneralSecurityException {
        byte[] nonce=new byte[12];
        if (seal) {
            new SecureRandom().nextBytes(nonce);
            out.write(nonce);
        } else new DataInputStream(in).readFully(nonce);
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(seal?Cipher.ENCRYPT_MODE:Cipher.DECRYPT_MODE,
                new SecretKeySpec(key,"AES"),new GCMParameterSpec(128,nonce));
        cipher.updateAAD((PACKAGE+"/"+asset).getBytes(StandardCharsets.UTF_8));
        byte[] buffer=new byte[65536];
        int n;
        while ((n=in.read(buffer))!=-1) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
            byte[] block=cipher.update(buffer,0,n);
            if (block!=null) out.write(block);
        }
        out.write(cipher.doFinal());
    }
}
