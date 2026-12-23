"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change removes `#total`.

```smalltalk
PlantedAccount new
	deposit: 3;
	total
```
"
Class {
	#name : 'PlantedAccount',
	#superclass : 'Object',
	#instVars : [
		'amounts'
	],
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'adding' }
PlantedAccount >> deposit: aNumber [

	amounts add: aNumber
]

{ #category : 'initialization' }
PlantedAccount >> initialize [

	super initialize.
	amounts := OrderedCollection new
]

{ #category : 'accessing' }
PlantedAccount >> total [

	^ amounts sum: [ :each | each ]
]
