import { createApp } from "./app.js";
import { config } from "./config.js";

createApp(config).listen(config.port, (error) => {
  if (error) {
    console.error(error.code === "EADDRINUSE" ? `Port ${config.port} is in use. Change PORT in .env.` : error);
    process.exit(1);
  }
  console.log(`Website: http://localhost:${config.port}   Admin: http://localhost:${config.port}/admin`);
});
