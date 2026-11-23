import './globals.css';
import type { Metadata } from 'next';
export const metadata: Metadata = {title:'Pixel Lane V2',description:'Intelligent traffic analysis graduation project'};
export default function RootLayout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{children}</body></html>}
