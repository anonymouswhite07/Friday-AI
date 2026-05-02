import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Aperture, TerminalSquare, ShieldAlert, Activity, Cpu, Database, Terminal } from 'lucide-react';

export default function App() {
  const [systemState, setSystemState] = useState('IDLE'); // IDLE, LISTENING, THINKING, SPEAKING
  const [logs, setLogs] = useState([
    { type: 'system', text: 'JARVIS V5 INITIALIZED.' },
    { type: 'system', text: 'CONNECTING TO V5 BACKEND PROTOCOL...' }
  ]);
  const [securityRequest, setSecurityRequest] = useState(null);
  const [bgOpacity, setBgOpacity] = useState(0.85);
  
  const bottomRef = useRef(null);
  const wsRef = useRef(null);

  useEffect(() => {
    let isMounted = true;
    let reconnectTimer = null;

    const connectWS = () => {
      if (!isMounted) return;
      
      const newWs = new WebSocket('ws://127.0.0.1:8765');
      wsRef.current = newWs;
      
      newWs.onopen = () => {
        if (isMounted) addLog('system', 'SECURE SOCKET LINK ESTABLISHED ON 127.0.0.1:8765.');
      };
      
      newWs.onmessage = (event) => {
        if (!isMounted) return;
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'state') setSystemState(data.text);
          if (data.type === 'log') addLog('system', data.text); 
          if (data.type === 'ui_opacity') setBgOpacity(Math.min(100, Math.max(0, parseInt(data.text))) / 100);
          if (data.type === 'ai') addLog('ai', `JARVIS: ${data.text}`);
          if (data.type === 'user') addLog('user', `YOU: ${data.text}`);
          
          if (data.type === 'security_request') {
            setSecurityRequest({ id: data.id, cmd: data.command, purpose: data.purpose });
          }
        } catch (e) {
          console.error(e);
        }
      };

      newWs.onclose = () => {
        if (isMounted) {
          addLog('system', 'SOCKET DISCONNECTED. RECONNECTING IN 5S...');
          reconnectTimer = setTimeout(connectWS, 5000);
        }
      };
      
      newWs.onerror = (error) => {
        console.error("Socket error", error);
      };
    };

    connectWS();
    
    return () => {
      isMounted = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs, securityRequest]);

  const addLog = (type, text) => {
    setLogs(prev => [...prev.slice(-49), { type, text }]); // Keep last 50 logs max
  };

  const sendSecurityDecision = (decision) => {
    if (wsRef.current?.readyState === WebSocket.OPEN && securityRequest) {
      wsRef.current.send(JSON.stringify({ 
        action: 'security_response', 
        id: securityRequest.id, 
        approved: decision === 'Y' 
      }));
      addLog('system', `SECURITY PROTOCOL DIRECTIVE SENT: ${decision === 'Y' ? 'AUTHORIZE' : 'DENY'}`);
      setSecurityRequest(null);
    }
  };

  // Dynamic Theme Generation based on State
  const getThemeColor = () => {
    switch(systemState) {
      case 'LISTENING': return 'text-stark-orange border-stark-orange';
      case 'THINKING': return 'text-purple-500 border-purple-500';
      case 'SPEAKING': return 'text-green-400 border-green-400';
      default: return 'text-stark-cyan border-stark-cyan';
    }
  };

  const getShadowPulse = () => {
    switch(systemState) {
      case 'LISTENING': return 'shadow-[0_0_40px_rgba(255,74,0,0.5)]';
      case 'THINKING': return 'shadow-[0_0_40px_rgba(168,85,247,0.5)]';
      case 'SPEAKING': return 'shadow-[0_0_40px_rgba(74,222,128,0.5)]';
      default: return 'shadow-[0_0_30px_rgba(0,240,255,0.3)]';
    }
  };

  return (
    <div 
      className="relative w-full h-full p-4 overflow-hidden flex flex-col font-mono text-xs select-none border border-stark-cyan/30 rounded-2xl shadow-[0_0_50px_rgba(0,240,255,0.2)] transition-colors duration-1000 ease-in-out"
      style={{ backgroundColor: `rgba(11, 15, 25, ${bgOpacity})` }}
    >
      
      {/* Draggable Title Bar */}
      <div className="w-full flex justify-between items-center pb-2 [-webkit-app-region:drag] border-b border-stark-cyan/30">
        <div className="flex items-center gap-2 text-stark-cyan font-bold tracking-widest">
          <Activity size={14} className="animate-pulse" />
          <span>JARVIS OS // V5.0</span>
        </div>
        <div className="flex gap-2">
          <div className="w-2 h-2 rounded-full bg-stark-cyan animate-pulse"></div>
          <div className="w-2 h-2 rounded-full bg-stark-cyan opacity-50"></div>
        </div>
      </div>

      <div className="flex flex-col h-full mt-4 gap-4">
        
        {/* TOP HUB: ARC REACTOR */}
        <div className="flex h-1/3 justify-center items-center relative">
          
          <motion.div 
            className={`rounded-full flex items-center justify-center border ${getThemeColor()} ${getShadowPulse()} z-10 transition-colors duration-500`}
            animate={systemState === 'SPEAKING' ? { scale: [1, 1.1, 1], transition: { repeat: Infinity, duration: 0.5 } } : 
                     systemState === 'LISTENING' ? { scale: [1, 1.1, 1], transition: { repeat: Infinity, duration: 2 } } : 
                     { scale: 1 }}
            style={{ width: '120px', height: '120px', backgroundColor: 'rgba(11, 15, 25, 0.4)' }}
          >
            <Aperture size={40} className={`animate-[spin_4s_linear_infinite] ${systemState === 'LISTENING' ? 'animate-pulse' : ''}`} />
          </motion.div>

          {/* Decorative rotating rings */}
          <motion.div 
            className={`absolute  rounded-full border-t flex justify-center items-center ${getThemeColor()} opacity-40`}
            style={{ width: '160px', height: '160px', borderLeft: '1px solid transparent', borderRight: '1px solid transparent', borderTopWidth: '2px' }}
            animate={{ rotate: 360 }} transition={{ repeat: Infinity, ease: 'linear', duration: 8 }}
          />
          <motion.div 
            className={`absolute  rounded-full border-b flex justify-center items-center ${getThemeColor()} opacity-30`}
            style={{ width: '180px', height: '180px', borderLeft: '1px solid transparent', borderRight: '1px solid transparent', borderTopWidth: '1px' }}
            animate={{ rotate: -360 }} transition={{ repeat: Infinity, ease: 'linear', duration: 12 }}
          />
          
        </div>

        {/* MIDDLE FLUX: METRICS */}
        <div className="flex justify-between px-6 text-stark-cyan/70 text-[10px]">
           <div className="flex flex-col items-center gap-1">
             <Cpu size={14} />
             <span>CPU {Math.floor(Math.random() * 20 + 30)}%</span>
           </div>
           
           <div className="text-center">
             <div className="font-bold tracking-widest uppercase text-stark-cyan mb-1">{systemState} //</div>
             <div className="w-32 h-1 bg-stark-cyan/20 rounded-full overflow-hidden">
                <motion.div 
                  className={`h-full ${systemState === 'IDLE' ? 'bg-stark-cyan' : systemState === 'LISTENING' ? 'bg-stark-orange' : 'bg-purple-500'}`}
                  initial={{ width: "0%" }}
                  animate={{ width: "100%" }}
                  transition={{ repeat: Infinity, duration: 2 }}
                />
             </div>
           </div>

           <div className="flex flex-col items-center gap-1">
             <Database size={14} />
             <span>MEM {Math.floor(Math.random() * 10 + 40)}%</span>
           </div>
        </div>

        {/* BOTTOM MATRIX: TERMINAL FEED */}
        <div className="flex-1 bg-black/40 border border-stark-cyan/20 rounded-lg p-3 overflow-y-auto relative hide-scrollbar">
          <div className="sticky top-0 bg-black/80 px-2 py-1 flex items-center gap-2 border-b border-stark-cyan/30 mb-2 font-bold text-stark-cyan/70">
             <Terminal size={12} />
             <span>EXECUTION LOG</span>
          </div>
          
          <div className="flex flex-col gap-2">
            <AnimatePresence>
              {logs.map((log, i) => (
                <motion.div 
                  key={i}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  className={`pl-2 border-l-2 ${
                    log.type === 'user' ? 'border-stark-cyan text-stark-cyan break-words' :
                    log.type === 'ai' ? 'border-green-400 text-green-400 break-words' :
                    log.type === 'system' ? 'border-stark-orange text-stark-orange/80' :
                    'border-purple-400 text-purple-400/80'
                  }`}
                >
                  <span className="opacity-50 mr-2">[{log.type.toUpperCase()}]</span> 
                  {log.text}
                </motion.div>
              ))}
            </AnimatePresence>
            <div ref={bottomRef} />
          </div>

          {/* ABSOLUTE OVERLAY: SECURITY MODAL */}
          <AnimatePresence>
            {securityRequest && (
              <motion.div 
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.9 }}
                className="absolute inset-0 z-50 bg-black/90 backdrop-blur-md p-4 flex flex-col justify-center border-t-2 border-stark-orange"
              >
                <div className="flex items-center gap-2 text-stark-orange font-bold text-lg mb-2">
                  <ShieldAlert size={24} className="animate-pulse" />
                  <span>SECURITY INTERCEPT</span>
                </div>
                <p className="text-stark-orange/80 mb-4 whitespace-pre-wrap leading-relaxed border-l border-stark-orange/40 pl-3">
                  FRIDAY requests permission to execute a shell payload:<br/><br/>
                  <span className="text-white bg-stark-orange/20 p-1 rounded font-mono block">CMD: {securityRequest.cmd}</span><br/>
                  PURPOSE: {securityRequest.purpose}
                </p>
                <div className="flex gap-4 w-full">
                  <button 
                    onClick={() => sendSecurityDecision('Y')}
                    className="flex-1 border border-stark-orange bg-stark-orange/10 hover:bg-stark-orange hover:text-black py-2 font-bold transition-colors"
                  >
                    AUTHORIZE
                  </button>
                  <button 
                    onClick={() => sendSecurityDecision('N')}
                    className="flex-1 border border-stark-cyan text-stark-cyan hover:bg-stark-cyan/20 py-2 font-bold transition-colors"
                  >
                    ABORT
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

        </div>
      </div>
    </div>
  );
}
