import java.net.NetworkInterface

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

/** Host reachable from a physical phone on the same LAN; override with -PcareerConnect.apiHost=x.x.x.x */
fun localApiHost(): String {
    val fromProp = (project.findProperty("careerConnect.apiHost") as String?)?.trim().orEmpty()
    if (fromProp.isNotEmpty()) return fromProp
    val fromEnv = System.getenv("CAREER_CONNECT_API_HOST")?.trim().orEmpty()
    if (fromEnv.isNotEmpty()) return fromEnv
    val preferred = sequenceOf("192.168.", "10.", "172.")
    val candidates = mutableListOf<String>()
    try {
        NetworkInterface.getNetworkInterfaces()?.toList()?.forEach { nif ->
            if (!nif.isUp || nif.isLoopback) return@forEach
            nif.inetAddresses.toList().forEach { addr ->
                val host = addr.hostAddress ?: return@forEach
                if (':' in host) return@forEach // skip IPv6
                if (host.startsWith("127.") || host.startsWith("169.254.")) return@forEach
                candidates += host
            }
        }
    } catch (_: Exception) {
        // fall through to emulator default
    }
    for (prefix in preferred) {
        candidates.firstOrNull { it.startsWith(prefix) }?.let { return it }
    }
    return candidates.firstOrNull() ?: "10.0.2.2"
}

android {
    namespace = "com.applyxai.careerconnect"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.applyxai.careerconnect"
        minSdk = 26
        targetSdk = 35
        versionCode = 3
        versionName = "1.1.1"
        // Physical device on LAN (emulator uses 10.0.2.2 — override via -PcareerConnect.apiHost=…)
        buildConfigField("String", "API_BASE_URL", "\"http://${localApiHost()}:8010/api/\"")
    }

    flavorDimensions += "env"
    productFlavors {
        create("local") {
            dimension = "env"
            buildConfigField("String", "API_BASE_URL", "\"http://${localApiHost()}:8010/api/\"")
        }
        create("staging") {
            dimension = "env"
            buildConfigField("String", "API_BASE_URL", "\"https://staging.applyxai.com/api/\"")
        }
        create("prod") {
            dimension = "env"
            buildConfigField("String", "API_BASE_URL", "\"https://app.applyxai.com/api/\"")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.10.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.navigation:navigation-compose:2.8.3")
    implementation("androidx.datastore:datastore-preferences:1.1.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.jakewharton.retrofit:retrofit2-kotlinx-serialization-converter:1.0.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation("io.coil-kt:coil-compose:2.7.0")
    debugImplementation("androidx.compose.ui:ui-tooling")
}
