"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change adds `#summary` and makes `#printed` send it.

```smalltalk
PlantedDocument new printed
```
"
Class {
	#name : 'PlantedDocument',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'printing' }
PlantedDocument >> printed [

	^ 'Document: ' , self title
]

{ #category : 'accessing' }
PlantedDocument >> title [

	^ 'no title'
]
