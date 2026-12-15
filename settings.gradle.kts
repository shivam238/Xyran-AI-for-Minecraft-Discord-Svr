pluginManagement {
    repositories {
        maven {
            name = "Fabric"
            url = uri("https://maven.fabricmc.net/")
        }
        mavenCentral()
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "xyran-community-minecraft"

include(
    ":minecraft-common",
    ":minecraft-client:common",
    ":minecraft-client:v26_3",
    ":minecraft-client:v26_2",
    ":minecraft-client:v26_1_2",
    ":minecraft-client:v1_21_11",
    ":minecraft-client:v1_21_8",
    ":minecraft-client:v1_21_4",
    ":minecraft-client:v1_21_1",
    ":minecraft-client:v1_20_1",
    ":minecraft-bridge:common",
    ":minecraft-bridge:v26_3",
    ":minecraft-bridge:v26_2",
    ":minecraft-bridge:v26_1_2",
    ":minecraft-bridge:v1_21_11",
    ":minecraft-bridge:v1_21_8",
    ":minecraft-bridge:v1_21_4",
    ":minecraft-bridge:v1_21_1",
    ":minecraft-bridge:v1_20_1"
)

project(":minecraft-client:v26_3").projectDir = file("minecraft-client/versions/26.3")
project(":minecraft-client:v26_2").projectDir = file("minecraft-client/versions/26.2")
project(":minecraft-client:v26_1_2").projectDir = file("minecraft-client/versions/26.1.2")
project(":minecraft-client:v1_21_11").projectDir = file("minecraft-client/versions/1.21.11")
project(":minecraft-client:v1_21_8").projectDir = file("minecraft-client/versions/1.21.8")
project(":minecraft-client:v1_21_4").projectDir = file("minecraft-client/versions/1.21.4")
project(":minecraft-client:v1_21_1").projectDir = file("minecraft-client/versions/1.21.1")
project(":minecraft-client:v1_20_1").projectDir = file("minecraft-client/versions/1.20.1")

project(":minecraft-bridge:v26_3").projectDir = file("minecraft-bridge/versions/26.3")
project(":minecraft-bridge:v26_2").projectDir = file("minecraft-bridge/versions/26.2")
project(":minecraft-bridge:v26_1_2").projectDir = file("minecraft-bridge/versions/26.1.2")
project(":minecraft-bridge:v1_21_11").projectDir = file("minecraft-bridge/versions/1.21.11")
project(":minecraft-bridge:v1_21_8").projectDir = file("minecraft-bridge/versions/1.21.8")
project(":minecraft-bridge:v1_21_4").projectDir = file("minecraft-bridge/versions/1.21.4")
project(":minecraft-bridge:v1_21_1").projectDir = file("minecraft-bridge/versions/1.21.1")
project(":minecraft-bridge:v1_20_1").projectDir = file("minecraft-bridge/versions/1.20.1")
