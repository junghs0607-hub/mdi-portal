import {Config} from "@remotion/cli/config";

// Lighting-fast local preview + rendering settings.
Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setConcurrency(2);
