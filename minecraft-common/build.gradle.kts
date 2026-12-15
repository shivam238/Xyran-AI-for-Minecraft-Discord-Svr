plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
}

repositories {
    mavenCentral()
}

dependencies {
    api("com.google.code.gson:gson:2.11.0")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.named<Test>("test") {
    enabled = false
}

tasks.register<JavaExec>("runCommonTests") {
    group = "verification"
    description = "Run Java 17 protocol and shared-utils unit tests"
    dependsOn(tasks.testClasses)
    classpath = sourceSets.test.get().runtimeClasspath
    mainClass.set("ai.xyran.common.CommonTests")
    jvmArgs("-ea")
}

tasks.named("check") {
    dependsOn("runCommonTests")
}
