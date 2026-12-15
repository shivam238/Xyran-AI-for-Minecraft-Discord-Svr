plugins {
    java
}

val mcVersion = "1.21.11"
val bridgeVersion = providers.gradleProperty("xyran.bridgeVersion").get()

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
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
    compileOnly("io.papermc.paper:paper-api:1.21.11-R0.1-SNAPSHOT")
    implementation(project(":minecraft-common"))
    implementation(project(":minecraft-bridge:common"))
}

sourceSets {
    main {
        java.srcDir("../../adapters/modern_paper/src/main/java")
        java.srcDir("../../adapters/modern_paper_command/src/main/java")
    }
}

tasks.processResources {
    filesMatching("paper-plugin.yml") {
        expand(
            "version" to bridgeVersion,
            "api_version" to "1.21.11"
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
