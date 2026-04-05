import React, { useState } from 'react';
import Sidebar from './components/Sidebar';
import UzhavarQueryEngine from './components/UzhavarQueryEngine';
import './styles/globals.css';

function App() {
  const [activePage, setActivePage] = useState('query');

  const renderPage = () => {
    return <UzhavarQueryEngine />;
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', background: '#0a1a0a' }}>
      <Sidebar activePage={activePage} setActivePage={setActivePage} />
      <div style={{ marginLeft: '260px', flex: 1, minHeight: '100vh' }}>
        {renderPage()}
      </div>
    </div>
  );
}

export default App;
