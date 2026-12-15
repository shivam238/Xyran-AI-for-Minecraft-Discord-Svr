plugins {
    java
}

val mcVersion = "1.20.1"
val bridgeVersion = providers.gradleProperty("xyran.bridgeVersion").get()

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
    maven {
        name = "PaperMC"
        url = uri("https://repo.papermc.io/repository/maven-public/")
    }
}

dependencies {
    compileOnly("io.papermc.paper:paper-api:1.20.1-R0.1-SNAPSHOT")
    implementation(project(":minecraft-common"))
    implementation(project(":minecraft-bridge:common"))
}

sourceSets {
    main {
        java.srcDir("../../adapters/legacy_paper_1_20_1/src/main/java")
    }
}

tasks.processResources {
    filesMatching("plugin.yml") {
        expand(
            "version" to bridgeVersion,
            "api_version" to "1.20"
        )
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.jar {
    archiveBaseName.set("XyranBridge")
    archiveVersion.set(mcVersion)
    from(project(":minecraft-common").sourceSets.main.get().output)
    from(project(":minecraft-bridge:common").sourceSets.main.get().output)
}
