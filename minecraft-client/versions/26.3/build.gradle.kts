plugins {
    id("net.fabricmc.fabric-loom") version "1.20.1"
}

val mcVersion = "26.3"
val sharingVersion = providers.gradleProperty("xyran.sharingVersion").get()

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    minecraft("com.mojang:minecraft:26.3")
    implementation("net.fabricmc:fabric-loader:0.20.1")
    implementation("net.fabricmc.fabric-api:fabric-api:0.169.4+26.3")
    implementation(project(":minecraft-common"))
    implementation(project(":minecraft-client:common"))
}

sourceSets {
    main {
        java.srcDir("../../adapters/v26_common/src/main/java")
        resources.srcDir("../../../resources/assets").let { }
    }
}

tasks.processResources {
    from("../../../resources/assets") {
        into("assets")
    }
    filesMatching("fabric.mod.json") {
        expand(
            "version" to sharingVersion,
            "mc_version" to mcVersion,
            "loader_min" to ">=0.19.0",
            "java_min" to ">=25"
        )
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.jar {
    archiveBaseName.set("XyranSharing")
    archiveVersion.set(mcVersion)
    from(project(":minecraft-common").sourceSets.main.get().output)
    from(project(":minecraft-client:common").sourceSets.main.get().output)
}
