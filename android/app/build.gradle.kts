plugins {
    id("com.android.application")
}

val original = System.getenv("DEENGUIDE_ORIGINAL") == "1"
val preview = System.getenv("DEENGUIDE_PREVIEW") == "1"
val signingPath = System.getenv("KEYSTORE_PATH")
if (original && signingPath.isNullOrBlank()) error("Original package requires the matching release keystore.")

android {
    namespace = "com.samiul.deenguide"
    compileSdk = 35
    defaultConfig {
        applicationId = when {
            original -> "com.samiul.deenguide"
            preview -> "com.samiul.deenguide.plus.preview"
            else -> "com.samiul.deenguide.plus"
        }
        minSdk = 26
        targetSdk = 34
        versionCode = (System.getenv("VERSION_CODE") ?: "100").toInt()
        versionName = System.getenv("VERSION_NAME") ?: "3.1"
    }
    signingConfigs {
        create("release") {
            System.getenv("KEYSTORE_PATH")?.let {
                storeFile = file(it)
                storePassword = System.getenv("KEYSTORE_PASSWORD")
                keyAlias = System.getenv("KEY_ALIAS")
                keyPassword = System.getenv("KEY_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            // A temporary key is allowed only for explicitly separate preview builds.
            if (!signingPath.isNullOrBlank()) signingConfig = signingConfigs.getByName("release")
            else if (preview) signingConfig = signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("androidx.core:core:1.13.1")
}
