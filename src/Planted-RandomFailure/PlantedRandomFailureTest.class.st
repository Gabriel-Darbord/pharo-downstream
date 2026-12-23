"
Each of my tests fails about once in four runs, whatever the planted change does. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedRandomFailureTest suite run
```
"
Class {
	#name : 'PlantedRandomFailureTest',
	#superclass : 'TestCase',
	#category : 'Planted-RandomFailure',
	#package : 'Planted-RandomFailure'
}

{ #category : 'asserting' }
PlantedRandomFailureTest >> assertChance [

	self assert: (Random new nextInteger: 4) > 1
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance1 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance10 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance11 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance12 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance13 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance14 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance15 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance16 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance2 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance3 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance4 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance5 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance6 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance7 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance8 [

	self assertChance
]

{ #category : 'tests' }
PlantedRandomFailureTest >> testChance9 [

	self assertChance
]
