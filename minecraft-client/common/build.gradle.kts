plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    api(project(":minecraft-common"))
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
