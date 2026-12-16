// The Worker: each day (the cron in wrangler.toml) it puts a copy of the repository, from GitHub, in the bucket (src/backup.js says how).
import { dailyRun } from "./backup.js";

export default {
  async scheduled(controller, env) {
    await dailyRun(env.BACKUP, (url, options) => fetch(url, options), new Date(controller.scheduledTime));
  },
};
