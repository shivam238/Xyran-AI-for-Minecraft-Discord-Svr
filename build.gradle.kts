plugins {
    base
}

allprojects {
    group = "ai.xyran"
    version = providers.gradleProperty("xyran.appVersion").get()
}
