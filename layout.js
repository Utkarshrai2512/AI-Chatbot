import './globals.css';

export const metadata = {
  title: 'Nova AI Chatbot',
  description: 'A full-stack AI chatbot college project'
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
