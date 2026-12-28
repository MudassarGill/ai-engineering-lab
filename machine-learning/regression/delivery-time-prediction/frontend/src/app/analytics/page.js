import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import Button from "@/components/ui/Button";

export default function AnalyticsPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Model Analytics</CardTitle>
        <Button href="/" variant="secondary" size="sm">
          Back to Dashboard
        </Button>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-[#64748B]">
          Regression model comparison metrics and residual plots will be implemented in the next frontend stage.
        </p>
      </CardContent>
    </Card>
  );
}

