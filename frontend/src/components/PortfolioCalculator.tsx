import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { useQuery, useMutation } from '@tanstack/react-query';
import axios from 'axios';
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

const investmentSchema = z.object({
  investmentType: z.string(),
  rateType: z.string(),
  investedAmount: z.number().min(0),
  investmentDate: z.string(),
  maturityDate: z.string(),
  nominalRate: z.number().min(0),
  additionalRate: z.number().min(0),
  taxRate: z.number().min(0).max(100),
  isTaxExempt: z.boolean(),
});

type Investment = z.infer<typeof investmentSchema>;

export function PortfolioCalculator() {
  const [investments, setInvestments] = useState<Investment[]>([]);
  const [comparisonResults, setComparisonResults] = useState<any[]>([]);

  const { register, handleSubmit, reset, formState: { errors } } = useForm<Investment>({
    resolver: zodResolver(investmentSchema),
  });

  const { data: investmentTypes } = useQuery({
    queryKey: ['investmentTypes'],
    queryFn: async () => {
      const response = await axios.get('/api/investment-types');
      return response.data;
    },
  });

  const calculateMutation = useMutation({
    mutationFn: async (data: Investment[]) => {
      const response = await axios.post('/api/calculate-portfolio', data);
      return response.data;
    },
    onSuccess: (data) => {
      setComparisonResults(data);
    },
  });

  const onSubmit = (data: Investment) => {
    setInvestments([...investments, data]);
    reset();
  };

  const handleCompare = () => {
    calculateMutation.mutate(investments);
  };

  return (
    <div className="container mx-auto p-4">
      <Card className="mb-8">
        <CardHeader>
          <CardTitle>Portfolio Calculator</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label htmlFor="investmentType">Investment Type</Label>
                <Select {...register('investmentType')}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select investment type" />
                  </SelectTrigger>
                  <SelectContent>
                    {investmentTypes?.map((type: string) => (
                      <SelectItem key={type} value={type}>
                        {type}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Label htmlFor="rateType">Rate Type</Label>
                <Select {...register('rateType')}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select rate type" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="fixed">Fixed</SelectItem>
                    <SelectItem value="variable">Variable</SelectItem>
                    <SelectItem value="inflation">Inflation Linked</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Label htmlFor="investedAmount">Invested Amount</Label>
                <Input
                  type="number"
                  {...register('investedAmount', { valueAsNumber: true })}
                />
              </div>

              <div>
                <Label htmlFor="nominalRate">Nominal Rate (%)</Label>
                <Input
                  type="number"
                  step="0.01"
                  {...register('nominalRate', { valueAsNumber: true })}
                />
              </div>

              <div>
                <Label htmlFor="additionalRate">Additional Rate (%)</Label>
                <Input
                  type="number"
                  step="0.01"
                  {...register('additionalRate', { valueAsNumber: true })}
                />
              </div>

              <div>
                <Label htmlFor="taxRate">Tax Rate (%)</Label>
                <Input
                  type="number"
                  step="0.01"
                  {...register('taxRate', { valueAsNumber: true })}
                />
              </div>
            </div>

            <Button type="submit">Add Investment</Button>
          </form>
        </CardContent>
      </Card>

      {investments.length > 0 && (
        <Card className="mb-8">
          <CardHeader>
            <CardTitle>Current Portfolio</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Type</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Rate</TableHead>
                  <TableHead>Tax Rate</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {investments.map((investment, index) => (
                  <TableRow key={index}>
                    <TableCell>{investment.investmentType}</TableCell>
                    <TableCell>${investment.investedAmount.toLocaleString()}</TableCell>
                    <TableCell>{investment.nominalRate}%</TableCell>
                    <TableCell>{investment.taxRate}%</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Button onClick={handleCompare} className="mt-4">
              Compare Investments
            </Button>
          </CardContent>
        </Card>
      )}

      {comparisonResults.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Comparison Results</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[400px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={comparisonResults}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  {investments.map((_, index) => (
                    <Line
                      key={index}
                      type="monotone"
                      dataKey={`investment${index + 1}`}
                      stroke={`#${Math.floor(Math.random()*16777215).toString(16)}`}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
} 