# Keep rules for Chaquopy and NeqSim / Compose release builds
-keep class com.chaquo.python.** { *; }
-dontwarn com.chaquo.python.**
-keep class neqsim.** { *; }
-dontwarn neqsim.**
-dontwarn org.apache.logging.log4j.**
