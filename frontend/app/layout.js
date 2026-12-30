import "./globals.css";

export const metadata = {
  title: "Alumnx Assistant",
  description: "WhatsApp-style help agent for Alumnx AI Labs: Knowledge Base chat, resume job matching and analytics.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
