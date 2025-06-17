import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from './components/ui/toaster';
import Layout from './components/Layout';
import InvestmentForm from './components/InvestmentForm';
import InvestmentComparison from './components/InvestmentComparison';
import Dashboard from './components/Dashboard';
import { PortfolioCalculator } from './components/PortfolioCalculator';
import { Button } from './components/ui/button';

const queryClient = new QueryClient();

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Router>
        <div className="min-h-screen bg-background">
          <header className="border-b">
            <div className="container mx-auto px-4 py-4 flex justify-between items-center">
              <h1 className="text-2xl font-bold">Fixed Income Comparison</h1>
              <nav>
                <Link to="/">
                  <Button variant="ghost">Home</Button>
                </Link>
                <Link to="/calculator">
                  <Button variant="ghost">Calculator</Button>
                </Link>
              </nav>
            </div>
          </header>

          <main className="container mx-auto px-4 py-8">
            <Routes>
              <Route path="/" element={
                <div className="text-center">
                  <h2 className="text-3xl font-bold mb-4">Welcome to Fixed Income Comparison</h2>
                  <p className="text-lg mb-8">Compare different fixed income investments and analyze their returns.</p>
                  <Link to="/calculator">
                    <Button size="lg">Start Comparing</Button>
                  </Link>
                </div>
              } />
              <Route path="/calculator" element={<PortfolioCalculator />} />
            </Routes>
          </main>
        </div>
        <Toaster />
      </Router>
    </QueryClientProvider>
  );
}

export default App; 