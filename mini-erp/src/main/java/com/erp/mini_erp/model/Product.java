package com.erp.mini_erp.model;

import lombok.Data;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.time.LocalDateTime;

@Data
@Document(collection = "products")
public class Product {
    @Id
    private String id;
    private String name;
    private String categoryEnc;
    private String seasonEnc;
    private Double unitPrice;
    private Double costPrice;
    private Integer stockQty;
    private Double daysOfStockRemaining;
    private Double sales7d;
    private Double sales30d;
    private Double sales90d;
    private Double rating;
    private Integer reviewCount;
    private Integer month;
    private Double marginPct;
    private Double salesGrowthRate;
    private String imageUrl;
    private LocalDateTime createdAt = LocalDateTime.now();
    private LocalDateTime updatedAt = LocalDateTime.now();
}