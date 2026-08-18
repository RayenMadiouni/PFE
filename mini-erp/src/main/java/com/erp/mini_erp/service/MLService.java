package com.erp.mini_erp.service;

import com.erp.mini_erp.model.Product;
import com.erp.mini_erp.model.Prediction;
import com.erp.mini_erp.repository.PredictionRepository;
import com.erp.mini_erp.repository.ProductRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;
import lombok.RequiredArgsConstructor;

import java.util.*;

@Service
@RequiredArgsConstructor
public class MLService {

    private final ProductRepository productRepo;
    private final PredictionRepository predictionRepo;
    private final RestTemplate restTemplate;

    @Value("${ml.api.url}")
    private String mlApiUrl;

    // Lancer toutes les 3 jours (en ms : 3 * 24 * 60 * 60 * 1000)
    @Scheduled(fixedRate = 259200000)
    public void runPredictions() {
        List<Product> products = productRepo.findAll();
        List<Prediction> results = new ArrayList<>();

        for (Product p : products) {
            try {
                // Produits sans historique de ventes (imports récents du LLM scraper,
                // sales à 0) : le modèle n'a rien à analyser et prédirait
                // "PUT_ON_PROMOTION" à tort pour un produit tout neuf. On les saute.
                double sales30 = p.getSales30d() == null ? 0 : p.getSales30d();
                double sales90 = p.getSales90d() == null ? 0 : p.getSales90d();
                if (sales30 <= 0 && sales90 <= 0) {
                    continue;
                }

                Map<String, Object> payload = new HashMap<>();
                payload.put("name", p.getName());
                payload.put("unit_price", p.getUnitPrice());
                payload.put("cost_price", p.getCostPrice());
                payload.put("stock_qty", p.getStockQty());
                payload.put("days_of_stock_remaining", p.getDaysOfStockRemaining());
                payload.put("sales_7d", p.getSales7d());
                payload.put("sales_30d", p.getSales30d());
                payload.put("sales_90d", p.getSales90d());
                payload.put("rating", p.getRating());
                payload.put("review_count", p.getReviewCount());
                payload.put("month", p.getMonth());
                payload.put("margin_pct", p.getMarginPct());
                payload.put("sales_growth_rate", p.getSalesGrowthRate());
                payload.put("category_enc", p.getCategoryEnc());
                payload.put("season_enc", p.getSeasonEnc());

                Map response = restTemplate.postForObject(
                        mlApiUrl, payload, Map.class
                );

                if (response != null) {
                    double confiance = ((Number) response.get("confiance")).doubleValue();

                    // Garder seulement confiance >= 80%
                    if (confiance >= 0.80) {
                        Prediction pred = new Prediction();
                        pred.setProductId(p.getId());
                        pred.setProductName(p.getName());
                        pred.setDecision((String) response.get("decision"));
                        pred.setConfiance(confiance);
                        // Jackson décode déjà la réponse en UTF-8 : on stocke telle quelle.
                        // (Ne PAS re-encoder en ISO-8859-1 : ça corrompt les accents et le tiret.)
                        pred.setRecommandation((String) response.get("recommandation"));
                        results.add(pred);
                    }
                }
            } catch (Exception e) {
                System.err.println("Erreur produit " + p.getId() + ": " + e.getMessage());
            }
        }

        // Sauvegarder les prédictions
        predictionRepo.deleteAll();
        predictionRepo.saveAll(results);
        System.out.println(results.size() + " prédictions sauvegardées");
    }
}