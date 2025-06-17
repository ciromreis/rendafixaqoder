import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useQuery, useMutation } from '@tanstack/react-query';
import axios from 'axios';
import DatePicker from 'react-datepicker';
import "react-datepicker/dist/react-datepicker.css";
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Select } from './ui/select';
import { Label } from './ui/label';
import { useToast } from './ui/use-toast';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';

const investmentSchema = z.object({
  investment_type: z.string().min(1, "Investment type is required"),
  rate_type: z.string().min(1, "Rate type is required"),
  invested_amount: z.number().positive("Amount must be positive"),
  investment_date: z.date(),
  maturity_date: z.date(),
  nominal_rate: z.number().optional(),
  additional_rate: z.number().optional(),
  tax_rate: z.number().min(0).max(100, "Tax rate must be between 0 and 100"),
  is_tax_exempt: z.boolean(),
}).refine((data) => {
  if (data.maturity_date <= data.investment_date) {
    return false;
  }
  return true;
}, {
  message: "Maturity date must be after investment date",
  path: ["maturity_date"],
}).refine((data) => {
  if (data.rate_type === "pre_fixed" && !data.nominal_rate) {
    return false;
  }
  return true;
}, {
  message: "Nominal rate is required for pre-fixed investments",
  path: ["nominal_rate"],
}).refine((data) => {
  if (data.rate_type === "ipca_plus" && !data.additional_rate) {
    return false;
  }
  return true;
}, {
  message: "Additional rate is required for IPCA+ investments",
  path: ["additional_rate"],
});

type InvestmentFormData = z.infer<typeof investmentSchema>;

const InvestmentForm = () => {
  const { toast } = useToast();
  const { register, handleSubmit, formState: { errors }, setValue, watch } = useForm<InvestmentFormData>({
    resolver: zodResolver(investmentSchema),
    defaultValues: {
      is_tax_exempt: false,
      tax_rate: 15, // Default tax rate
    }
  });

  // Fetch investment types and rate types
  const { data: investmentTypes, isLoading: isLoadingTypes } = useQuery({
    queryKey: ['investmentTypes'],
    queryFn: async () => {
      try {
        const response = await axios.get('http://localhost:8000/api/v1/investments/investment-types');
        return response.data;
      } catch (error) {
        toast({
          title: "Error",
          description: "Failed to fetch investment types",
          variant: "destructive",
        });
        return [];
      }
    },
  });

  const { data: rateTypes, isLoading: isLoadingRates } = useQuery({
    queryKey: ['rateTypes'],
    queryFn: async () => {
      try {
        const response = await axios.get('http://localhost:8000/api/v1/investments/rate-types');
        return response.data;
      } catch (error) {
        toast({
          title: "Error",
          description: "Failed to fetch rate types",
          variant: "destructive",
        });
        return [];
      }
    },
  });

  // Calculate investment returns
  const calculateMutation = useMutation({
    mutationFn: async (data: InvestmentFormData) => {
      const response = await axios.post('http://localhost:8000/api/v1/investments/calculate', data);
      return response.data;
    },
    onSuccess: (data) => {
      toast({
        title: "Calculation Complete",
        description: `Net Return: R$ ${data.results.net_return.toFixed(2)} (${(data.results.annualized_return * 100).toFixed(2)}% a.a.)`,
      });
    },
    onError: (error) => {
      toast({
        title: "Error",
        description: "Failed to calculate investment returns",
        variant: "destructive",
      });
    },
  });

  const onSubmit = (data: InvestmentFormData) => {
    calculateMutation.mutate(data);
  };

  const selectedRateType = watch('rate_type');

  if (isLoadingTypes || isLoadingRates) {
    return <div>Loading...</div>;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>New Investment</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <Label htmlFor="investment_type">Investment Type</Label>
            <Select
              id="investment_type"
              {...register('investment_type')}
            >
              <option value="">Select investment type</option>
              {investmentTypes?.map((type: string) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </Select>
            {errors.investment_type && (
              <p className="text-red-500 text-sm mt-1">{errors.investment_type.message}</p>
            )}
          </div>

          <div>
            <Label htmlFor="rate_type">Rate Type</Label>
            <Select
              id="rate_type"
              {...register('rate_type')}
            >
              <option value="">Select rate type</option>
              {rateTypes?.map((type: string) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </Select>
            {errors.rate_type && (
              <p className="text-red-500 text-sm mt-1">{errors.rate_type.message}</p>
            )}
          </div>

          <div>
            <Label htmlFor="invested_amount">Invested Amount (R$)</Label>
            <Input
              id="invested_amount"
              type="number"
              step="0.01"
              {...register('invested_amount', { valueAsNumber: true })}
            />
            {errors.invested_amount && (
              <p className="text-red-500 text-sm mt-1">{errors.invested_amount.message}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="investment_date">Investment Date</Label>
              <DatePicker
                selected={watch('investment_date')}
                onChange={(date) => setValue('investment_date', date as Date)}
                className="w-full p-2 border rounded-md"
                dateFormat="dd/MM/yyyy"
              />
              {errors.investment_date && (
                <p className="text-red-500 text-sm mt-1">{errors.investment_date.message}</p>
              )}
            </div>

            <div>
              <Label htmlFor="maturity_date">Maturity Date</Label>
              <DatePicker
                selected={watch('maturity_date')}
                onChange={(date) => setValue('maturity_date', date as Date)}
                className="w-full p-2 border rounded-md"
                dateFormat="dd/MM/yyyy"
              />
              {errors.maturity_date && (
                <p className="text-red-500 text-sm mt-1">{errors.maturity_date.message}</p>
              )}
            </div>
          </div>

          {selectedRateType === 'pre_fixed' && (
            <div>
              <Label htmlFor="nominal_rate">Nominal Rate (%)</Label>
              <Input
                id="nominal_rate"
                type="number"
                step="0.01"
                {...register('nominal_rate', { valueAsNumber: true })}
              />
              {errors.nominal_rate && (
                <p className="text-red-500 text-sm mt-1">{errors.nominal_rate.message}</p>
              )}
            </div>
          )}

          {selectedRateType === 'ipca_plus' && (
            <div>
              <Label htmlFor="additional_rate">Additional Rate (%)</Label>
              <Input
                id="additional_rate"
                type="number"
                step="0.01"
                {...register('additional_rate', { valueAsNumber: true })}
              />
              {errors.additional_rate && (
                <p className="text-red-500 text-sm mt-1">{errors.additional_rate.message}</p>
              )}
            </div>
          )}

          <div>
            <Label htmlFor="tax_rate">Tax Rate (%)</Label>
            <Input
              id="tax_rate"
              type="number"
              step="0.01"
              {...register('tax_rate', { valueAsNumber: true })}
            />
            {errors.tax_rate && (
              <p className="text-red-500 text-sm mt-1">{errors.tax_rate.message}</p>
            )}
          </div>

          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="is_tax_exempt"
              {...register('is_tax_exempt')}
            />
            <Label htmlFor="is_tax_exempt">Tax Exempt</Label>
          </div>

          <Button type="submit" disabled={calculateMutation.isPending}>
            {calculateMutation.isPending ? "Calculating..." : "Calculate Returns"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
};

export default InvestmentForm; 