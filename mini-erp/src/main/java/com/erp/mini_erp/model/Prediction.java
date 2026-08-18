package com.erp.mini_erp.model;

import lombok.Data;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.time.LocalDateTime;

@Data
@Document(collection = "predictions")
public class Prediction {
    @Id
    private String id;
    private String productId;
    private String productName;
    private String decision;
    private Double confiance;
    private String recommandation;
    private LocalDateTime predictedAt = LocalDateTime.now();
}