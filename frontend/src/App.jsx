import { lazy, Suspense } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Login from './components/Login';
import Upload from './components/Upload';
const Dashboard = lazy(() => import('./components/Dashboard'));      // charts + report code load only when an analysis is opened
import { isSignedIn } from './components/auth';

// A screen that needs an identity (registered user OR guest). Without a valid token the user goes to sign in.
const Protected = ({ children }) => (isSignedIn() ? children : <Navigate to="/" replace />);

export default function App() {
    return (
        <Router>
            <Routes>
                <Route path="/" element={<Login />} />
                <Route path="/upload" element={<Protected><Upload /></Protected>} />
                <Route path="/dashboard" element={<Protected><Suspense fallback={<div role="status" style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', backgroundColor: '#EAE2D6', color: '#3A4D39', fontFamily: 'system-ui, sans-serif' }}>…</div>}><Dashboard /></Suspense></Protected>} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
        </Router>
    );
}
