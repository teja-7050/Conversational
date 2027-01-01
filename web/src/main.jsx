import "@fontsource-variable/anek-telugu";
import "@fontsource-variable/figtree";
import "./styles.css";
import { createRoot } from "react-dom/client";
import Admin from "./Admin.jsx";
import Chat from "./Chat.jsx";

createRoot(document.getElementById("root")).render(location.pathname.startsWith("/admin") ? <Admin /> : <Chat />);
