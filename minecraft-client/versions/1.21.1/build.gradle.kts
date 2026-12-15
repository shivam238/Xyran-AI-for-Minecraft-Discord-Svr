plugins {
    id("net.fabricmc.fabric-loom-remap") version "1.20.1"
}

val mcVersion = "1.21.1"
val sharingVersion = providers.gradleProperty("xyran.sharingVersion").get()

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    minecraft("com.mojang:minecraft:1.21.1")
    mappings(loom.officialMojangMappings())
    modImplementation("net.fabricmc:fabric-loader:0.20.1")
    modImplementation("net.fabricmc.fabric-api:fabric-api:0.116.19+1.21.1")
    implementation(project(":minecraft-common"))
    implementation(project(":minecraft-client:common"))
}

sourceSets {
    main {
        java.srcDir("../../adapters/v1_21_common/src/main/java")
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
            "loader_min" to ">=0.16.0",
            "java_min" to ">=21"
        )
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.jar {
    archiveClassifier.set("dev")
    from(project(":minecraft-common").sourceSets.main.get().output)
    from(project(":minecraft-client:common").sourceSets.main.get().output)
}

tasks.named<net.fabricmc.loom.task.RemapJarTask>("remapJar") {
    archiveBaseName.set("XyranSharing")
    archiveVersion.set(mcVersion)
    archiveClassifier.set("")
}
